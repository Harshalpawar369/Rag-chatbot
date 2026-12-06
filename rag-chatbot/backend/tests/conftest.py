import os

os.environ.update(
    ENV="test", SECRET_KEY="test-secret-key-for-unit-tests-only", GOOGLE_API_KEY="x", PINECONE_API_KEY="x",
    DATABASE_URL="sqlite+aiosqlite:///./test.db", FRONTEND_URL="http://localhost:3000", AUTH_RATE_LIMIT="10",
)

import pytest_asyncio  # noqa: E402
from httpx import ASGITransport, AsyncClient  # noqa: E402


@pytest_asyncio.fixture
async def client():
    from app.core.rate_limit import auth_limiter, chat_limiter
    from app.db.base import Base
    from app.db.session import engine
    from app.main import app

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
        await conn.run_sync(Base.metadata.create_all)
    auth_limiter.reset()
    chat_limiter.reset()
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
        yield c
