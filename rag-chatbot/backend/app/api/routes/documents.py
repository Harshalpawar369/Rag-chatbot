import logging
import os

from fastapi import APIRouter, Depends, HTTPException, UploadFile
from fastapi.concurrency import run_in_threadpool
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.cache import invalidate_user
from app.core.config import settings
from app.core.errors import classify, http_status
from app.core.users import current_active_user
from app.db.session import get_async_session
from app.models import Document, User
from app.schemas.chat import DocumentRead
from app.services import vector_store
from app.services.extract import SUPPORTED_LABEL, UnsupportedFile, chunk_text, extract_text
from app.services.llm import embed

router = APIRouter(prefix="/documents", tags=["documents"])
log = logging.getLogger("documents")
MAX_BYTES = settings.MAX_UPLOAD_MB * 1024 * 1024


@router.get("", response_model=list[DocumentRead])
async def list_documents(user: User = Depends(current_active_user), s: AsyncSession = Depends(get_async_session)):
    rows = await s.scalars(select(Document).where(Document.user_id == user.id).order_by(Document.created_at.desc()))
    return rows.all()


@router.post("", response_model=DocumentRead, status_code=201)
async def upload_document(file: UploadFile, user: User = Depends(current_active_user),
                          s: AsyncSession = Depends(get_async_session)):
    too_big = f"File is larger than {settings.MAX_UPLOAD_MB} MB."
    if file.size is not None and file.size > MAX_BYTES:
        raise HTTPException(413, too_big)
    data = await file.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise HTTPException(413, too_big)

    filename = os.path.basename(file.filename or "document.txt")[:200]
    try:
        text = await run_in_threadpool(extract_text, filename, data)
    except UnsupportedFile:
        raise HTTPException(415, f"Unsupported file. Supported types: {SUPPORTED_LABEL}.")
    except Exception:
        log.exception("extract failed")
        raise HTTPException(422, "Could not read this file. It may be corrupted or password-protected.")

    chunks = chunk_text(text)
    if not chunks:
        raise HTTPException(422, "No readable text found. Scanned or image-only files are not supported yet.")
    if len(chunks) > settings.MAX_CHUNKS:
        raise HTTPException(413, "This file is too large to index. Try a smaller one.")

    doc = Document(user_id=user.id, filename=filename, chunks=len(chunks))
    s.add(doc)
    await s.flush()
    try:
        vectors = await embed(chunks, "RETRIEVAL_DOCUMENT")
        await vector_store.upsert_chunks(str(user.id), str(doc.id), filename, chunks, vectors)
    except Exception as exc:
        log.exception("indexing failed")
        try:  # best effort: don't leave half-indexed vectors behind
            await vector_store.delete_document(str(user.id), str(doc.id), len(chunks))
        except Exception:
            pass
        code, message = classify(exc)
        raise HTTPException(http_status(code), message)
    await s.commit()
    invalidate_user(str(user.id))
    return doc


@router.delete("/{doc_id}", status_code=204)
async def delete_document(doc_id: str, user: User = Depends(current_active_user),
                          s: AsyncSession = Depends(get_async_session)):
    try:
        doc = await s.get(Document, doc_id)
    except Exception:
        raise HTTPException(404, "Document not found.")
    if not doc or doc.user_id != user.id:
        raise HTTPException(404, "Document not found.")
    await vector_store.delete_document(str(user.id), str(doc.id), doc.chunks)
    await s.delete(doc)
    await s.commit()
    invalidate_user(str(user.id))
