"""Chat over WebSocket, emitting AG-UI protocol events
(RUN_STARTED, TEXT_MESSAGE_START/CONTENT/END, RUN_FINISHED, RUN_ERROR, CUSTOM).

RUN_ERROR carries a `code`: invalid | rate_limited | busy | timeout | llm_error | error.
Nothing is saved for a failed run, so the client can safely retry the same message."""
import asyncio
import json
import logging
import uuid

from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from fastapi_users.db import SQLAlchemyUserDatabase
from sqlalchemy import select

from app.agent.graph import graph
from app.core.config import settings
from app.core.errors import classify
from app.core.rate_limit import chat_limiter
from app.core.users import UserManager, get_jwt_strategy
from app.db.session import async_session_maker
from app.models import Conversation, Message, OAuthAccount, User

router = APIRouter()
log = logging.getLogger("chat")
HISTORY_LIMIT = 10


async def _authenticate(ws: WebSocket) -> User | None:
    token = ws.cookies.get(settings.COOKIE_NAME)
    if not token:
        return None
    async with async_session_maker() as s:
        manager = UserManager(SQLAlchemyUserDatabase(s, User, OAuthAccount))
        user = await get_jwt_strategy().read_token(token, manager)
    return user if user and user.is_active else None


async def _prepare(user_id: uuid.UUID, conv_id_raw: str | None, text: str):
    """Returns (conversation, history, is_new). Creates the conversation if needed."""
    async with async_session_maker() as s:
        if conv_id_raw:
            conv = await s.get(Conversation, uuid.UUID(conv_id_raw))
            if not conv or conv.user_id != user_id:
                raise ValueError("Conversation not found.")
            rows = await s.scalars(
                select(Message).where(Message.conversation_id == conv.id).order_by(Message.id.desc()).limit(HISTORY_LIMIT)
            )
            return conv, [{"role": m.role, "content": m.content} for m in reversed(rows.all())], False
        conv = Conversation(user_id=user_id, title=text[:60])
        s.add(conv)
        await s.commit()
        return conv, [], True


async def _save_turn(conv_id: uuid.UUID, question: str, answer: str) -> None:
    async with async_session_maker() as s:
        s.add_all([
            Message(conversation_id=conv_id, role="user", content=question),
            Message(conversation_id=conv_id, role="assistant", content=answer),
        ])
        await s.commit()


async def _discard(conv_id: uuid.UUID) -> None:
    async with async_session_maker() as s:
        conv = await s.get(Conversation, conv_id)
        if conv:
            await s.delete(conv)
            await s.commit()


@router.websocket("/ws/chat")
async def chat(ws: WebSocket):
    # Cross-site WebSocket hijacking guard: only our frontend may connect.
    if ws.headers.get("origin") != settings.FRONTEND_URL:
        await ws.close(code=1008)
        return
    user = await _authenticate(ws)
    if not user:
        await ws.close(code=1008)
        return
    await ws.accept()

    async def send(event: dict) -> None:
        await ws.send_text(json.dumps(event))

    async def error(code: str, message: str) -> None:
        await send({"type": "RUN_ERROR", "code": code, "message": message})

    try:
        while True:
            try:
                data = json.loads(await ws.receive_text())
                text = str(data.get("message", "")).strip()
            except (ValueError, AttributeError):
                await error("invalid", "Invalid message.")
                continue
            if not text or len(text) > settings.MAX_MESSAGE_CHARS:
                await error("invalid", f"Messages must be 1-{settings.MAX_MESSAGE_CHARS} characters.")
                continue
            if not chat_limiter.allow(str(user.id)):
                await error("rate_limited", "You're sending messages too fast. Wait a moment and try again.")
                continue
            try:
                conv, history, is_new = await _prepare(user.id, data.get("conversation_id"), text)
            except ValueError:
                await error("invalid", "Conversation not found.")
                continue

            run_id, msg_id = str(uuid.uuid4()), str(uuid.uuid4())
            await send({"type": "RUN_STARTED", "threadId": str(conv.id), "runId": run_id})
            await send({"type": "CUSTOM", "name": "conversation", "value": {"id": str(conv.id), "title": conv.title}})
            await send({"type": "TEXT_MESSAGE_START", "messageId": msg_id, "role": "assistant"})
            parts: list[str] = []
            try:
                async with asyncio.timeout(settings.RUN_TIMEOUT_SECONDS):
                    state = {"user_id": str(user.id), "question": text, "history": history}
                    async for ev in graph.astream(state, stream_mode="custom"):
                        parts.append(ev["delta"])
                        await send({"type": "TEXT_MESSAGE_CONTENT", "messageId": msg_id, "delta": ev["delta"]})
            except WebSocketDisconnect:
                if is_new:
                    await _discard(conv.id)
                raise
            except Exception as exc:
                log.exception("run failed")  # details stay in logs, never sent to the client
                if is_new:
                    await _discard(conv.id)  # nothing was answered, so don't leave an empty chat
                code, message = classify(exc)
                await send({"type": "TEXT_MESSAGE_END", "messageId": msg_id})
                await error(code, message)
                continue
            await _save_turn(conv.id, text, "".join(parts))
            await send({"type": "TEXT_MESSAGE_END", "messageId": msg_id})
            await send({"type": "RUN_FINISHED", "threadId": str(conv.id), "runId": run_id})
    except WebSocketDisconnect:
        pass
