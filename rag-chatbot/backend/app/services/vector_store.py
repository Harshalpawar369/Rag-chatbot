"""Pinecone wrapper. One namespace per user => users can never retrieve each other's data."""
import asyncio
from functools import lru_cache

from pinecone import Pinecone, ServerlessSpec

from app.core.config import settings


@lru_cache
def _pc() -> Pinecone:
    return Pinecone(api_key=settings.PINECONE_API_KEY)


@lru_cache
def _index():
    return _pc().Index(settings.PINECONE_INDEX)


def ensure_index() -> None:
    pc = _pc()
    if not pc.has_index(settings.PINECONE_INDEX):
        pc.create_index(
            name=settings.PINECONE_INDEX,
            dimension=settings.EMBEDDING_DIM,
            metric="cosine",
            spec=ServerlessSpec(cloud=settings.PINECONE_CLOUD, region=settings.PINECONE_REGION),
        )


async def upsert_chunks(user_id: str, doc_id: str, filename: str, chunks: list[str], vectors: list[list[float]]):
    records = [
        {"id": f"{doc_id}#{i}", "values": v, "metadata": {"text": c, "filename": filename, "doc_id": doc_id}}
        for i, (c, v) in enumerate(zip(chunks, vectors))
    ]
    for i in range(0, len(records), 100):
        await asyncio.to_thread(_index().upsert, vectors=records[i:i + 100], namespace=user_id)


async def query(user_id: str, vector: list[float], top_k: int = 5) -> list[dict]:
    res = await asyncio.to_thread(
        _index().query, vector=vector, top_k=top_k, namespace=user_id, include_metadata=True
    )
    return [{"text": m.metadata["text"], "score": m.score, "filename": m.metadata["filename"]} for m in res.matches]


def _delete_doc_sync(user_id: str, doc_id: str) -> None:
    for ids in _index().list(prefix=f"{doc_id}#", namespace=user_id):
        _index().delete(ids=ids, namespace=user_id)


async def delete_document(user_id: str, doc_id: str) -> None:
    await asyncio.to_thread(_delete_doc_sync, user_id, doc_id)
