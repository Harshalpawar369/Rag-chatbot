import uuid

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.users import current_active_user
from app.db.session import get_async_session
from app.models import Conversation, Message, User
from app.schemas.chat import ConversationRead, MessageRead

router = APIRouter(prefix="/conversations", tags=["conversations"])


async def _owned(s: AsyncSession, conv_id: uuid.UUID, user: User) -> Conversation:
    conv = await s.get(Conversation, conv_id)
    if not conv or conv.user_id != user.id:  # 404 (not 403) so IDs can't be probed
        raise HTTPException(404, "Conversation not found.")
    return conv


@router.get("", response_model=list[ConversationRead])
async def list_conversations(user: User = Depends(current_active_user), s: AsyncSession = Depends(get_async_session)):
    rows = await s.scalars(
        select(Conversation).where(Conversation.user_id == user.id).order_by(Conversation.created_at.desc()).limit(100)
    )
    return rows.all()


@router.get("/{conv_id}/messages", response_model=list[MessageRead])
async def get_messages(conv_id: uuid.UUID, user: User = Depends(current_active_user),
                       s: AsyncSession = Depends(get_async_session)):
    conv = await _owned(s, conv_id, user)
    rows = await s.scalars(select(Message).where(Message.conversation_id == conv.id).order_by(Message.id))
    return rows.all()


@router.delete("/{conv_id}", status_code=204)
async def delete_conversation(conv_id: uuid.UUID, user: User = Depends(current_active_user),
                              s: AsyncSession = Depends(get_async_session)):
    await s.delete(await _owned(s, conv_id, user))
    await s.commit()
