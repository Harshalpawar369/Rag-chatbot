from app.core.cache import get_cached, set_cached
from app.services import vector_store
from app.services.guardrails import is_injection
from app.services.llm import embed

MIN_SCORE = 0.35


async def search(user_id: str, question: str) -> list[str]:
    cached = get_cached(user_id, question)
    if cached is not None:
        return cached
    [vector] = await embed([question], "RETRIEVAL_QUERY")
    matches = await vector_store.query(user_id, vector)
    # Indirect injection: a malicious PDF may carry instructions. Drop those chunks.
    chunks = [m["text"] for m in matches if m["score"] >= MIN_SCORE and not is_injection(m["text"])]
    set_cached(user_id, question, chunks)
    return chunks
