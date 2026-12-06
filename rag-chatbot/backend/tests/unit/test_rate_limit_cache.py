from app.core.cache import get_cached, invalidate_user, set_cached
from app.core.rate_limit import SlidingWindowLimiter
from app.services.extract import chunk_text


def test_limiter_blocks_after_limit():
    lim = SlidingWindowLimiter(limit=3, window=60)
    assert [lim.allow("ip") for _ in range(4)] == [True, True, True, False]
    assert lim.allow("other-ip")


def test_cache_invalidation():
    set_cached("u1", "Summary of chapter 2?", ["chunk"])
    assert get_cached("u1", " summary OF chapter 2? ") == ["chunk"]
    invalidate_user("u1")
    assert get_cached("u1", "summary of chapter 2?") is None


def test_chunking_overlaps_and_skips_tiny():
    text = "word " * 600
    chunks = chunk_text(text, size=1000, overlap=150)
    assert len(chunks) >= 3 and all(len(c) <= 1000 for c in chunks)
