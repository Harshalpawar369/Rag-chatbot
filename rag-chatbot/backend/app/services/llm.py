import asyncio
import math
from collections.abc import AsyncIterator
from functools import lru_cache

from google import genai
from google.genai import errors, types

from app.core.config import settings

RETRYABLE = {429, 500, 503, 504}


@lru_cache
def client() -> genai.Client:
    return genai.Client(api_key=settings.GOOGLE_API_KEY)


async def _retry(fn, tries: int = 3):
    """Retry transient Gemini errors with 1s, 2s backoff."""
    for attempt in range(tries):
        try:
            return await fn()
        except errors.APIError as e:
            if e.code not in RETRYABLE or attempt == tries - 1:
                raise
            await asyncio.sleep(2 ** attempt)


async def embed(texts: list[str], task_type: str) -> list[list[float]]:
    """task_type: RETRIEVAL_DOCUMENT for chunks, RETRIEVAL_QUERY for questions."""
    out: list[list[float]] = []
    for i in range(0, len(texts), 100):
        batch = texts[i:i + 100]
        res = await _retry(lambda: client().aio.models.embed_content(
            model=settings.EMBEDDING_MODEL,
            contents=batch,
            config=types.EmbedContentConfig(task_type=task_type, output_dimensionality=settings.EMBEDDING_DIM),
        ))
        for e in res.embeddings:
            norm = math.sqrt(sum(v * v for v in e.values)) or 1.0
            out.append([v / norm for v in e.values])
    return out


async def stream_answer(system: str, history: list[dict], user_text: str) -> AsyncIterator[str]:
    contents = [
        types.Content(role="model" if m["role"] == "assistant" else "user", parts=[types.Part(text=m["content"])])
        for m in history
    ]
    contents.append(types.Content(role="user", parts=[types.Part(text=user_text)]))
    config = types.GenerateContentConfig(system_instruction=system, temperature=0.2, max_output_tokens=1024)

    models = [settings.GEMINI_MODEL] + ([settings.GEMINI_FALLBACK_MODEL] if settings.GEMINI_FALLBACK_MODEL else [])
    last_error: Exception | None = None
    for model in models:
        for attempt in range(3):
            started = False
            try:
                stream = await client().aio.models.generate_content_stream(model=model, contents=contents, config=config)
                async for chunk in stream:
                    if chunk.text:
                        started = True
                        yield chunk.text
                return
            except errors.APIError as e:
                last_error = e
                if started or e.code not in RETRYABLE:
                    raise  # never retry after text was sent: the user would see duplicates
                await asyncio.sleep(2 ** attempt)
    raise last_error  # type: ignore[misc]
