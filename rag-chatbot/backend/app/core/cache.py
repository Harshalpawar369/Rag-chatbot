"""Retrieval cache. Keys include a per-user version so uploads/deletes invalidate."""
import hashlib
from collections import defaultdict

from cachetools import TTLCache

_cache: TTLCache = TTLCache(maxsize=2048, ttl=300)
_versions: dict[str, int] = defaultdict(int)


def _key(user_id: str, query: str) -> tuple:
    return (user_id, _versions[user_id], hashlib.sha256(query.strip().lower().encode()).hexdigest())


def get_cached(user_id: str, query: str):
    return _cache.get(_key(user_id, query))


def set_cached(user_id: str, query: str, value) -> None:
    _cache[_key(user_id, query)] = value


def invalidate_user(user_id: str) -> None:
    _versions[user_id] += 1
