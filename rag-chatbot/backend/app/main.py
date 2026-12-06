import asyncio
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes import conversations, documents, ws
from app.core.config import settings
from app.core.rate_limit import auth_rate_limit
from app.core.users import auth_backend, fastapi_users, google_oauth_client
from app.db.base import Base
from app.db.session import engine
from app.schemas.user import UserCreate, UserRead, UserUpdate
import app.models  # noqa: F401  (register tables)


@asynccontextmanager
async def lifespan(_: FastAPI):
    # Fine for a first deploy. For schema changes use Alembic migrations.
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    from app.services.vector_store import ensure_index
    await asyncio.to_thread(ensure_index)
    yield
    await engine.dispose()


prod = settings.ENV == "production"
app = FastAPI(title="RAG Chatbot API", lifespan=lifespan,
              docs_url=None if prod else "/docs", redoc_url=None, openapi_url=None if prod else "/openapi.json")

app.add_middleware(
    CORSMiddleware,
    allow_origins=[settings.FRONTEND_URL],
    allow_credentials=True,
    allow_methods=["GET", "POST", "PATCH", "DELETE"],
    allow_headers=["Content-Type"],
)


@app.middleware("http")
async def security_headers(request: Request, call_next):
    resp = await call_next(request)
    resp.headers["X-Content-Type-Options"] = "nosniff"
    resp.headers["X-Frame-Options"] = "DENY"
    resp.headers["Referrer-Policy"] = "no-referrer"
    resp.headers["Cache-Control"] = "no-store"
    if not request.url.path.startswith("/docs"):
        resp.headers["Content-Security-Policy"] = "default-src 'none'; frame-ancestors 'none'"
    return resp


limited = [Depends(auth_rate_limit)]  # brute-force protection on every /auth route
app.include_router(fastapi_users.get_auth_router(auth_backend), prefix="/auth", tags=["auth"], dependencies=limited)
app.include_router(fastapi_users.get_register_router(UserRead, UserCreate), prefix="/auth", tags=["auth"], dependencies=limited)
if settings.GOOGLE_CLIENT_ID:
    app.include_router(
        fastapi_users.get_oauth_router(
            google_oauth_client, auth_backend, settings.SECRET_KEY,
            redirect_url=f"{settings.FRONTEND_URL}/auth/callback",
            associate_by_email=True, is_verified_by_default=True,
        ),
        prefix="/auth/google", tags=["auth"], dependencies=limited,
    )
app.include_router(fastapi_users.get_users_router(UserRead, UserUpdate), prefix="/users", tags=["users"])
app.include_router(conversations.router)
app.include_router(documents.router)
app.include_router(ws.router)


@app.get("/health", tags=["meta"])
async def health():
    return {"status": "ok"}
