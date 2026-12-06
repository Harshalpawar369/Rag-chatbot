from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    ENV: str = "development"
    SECRET_KEY: str
    DATABASE_URL: str = "postgresql+asyncpg://postgres:postgres@localhost:5432/ragbot"
    FRONTEND_URL: str = "http://localhost:3000"
    COOKIE_SECURE: bool = False
    COOKIE_NAME: str = "rag_auth"
    TOKEN_LIFETIME_SECONDS: int = 3600

    GOOGLE_API_KEY: str
    GEMINI_MODEL: str = "gemini-2.5-flash"
    GEMINI_FALLBACK_MODEL: str = ""  # optional second model used if the first is overloaded
    EMBEDDING_MODEL: str = "gemini-embedding-001"
    EMBEDDING_DIM: int = 768

    PINECONE_API_KEY: str
    PINECONE_INDEX: str = "rag-chatbot-v1"
    PINECONE_CLOUD: str = "aws"
    PINECONE_REGION: str = "us-east-1"

    GOOGLE_CLIENT_ID: str = ""
    GOOGLE_CLIENT_SECRET: str = ""

    AUTH_RATE_LIMIT: int = 10  # requests / minute / IP on /auth/*
    CHAT_RATE_LIMIT: int = 20  # messages / minute / user
    MAX_UPLOAD_MB: int = 10
    MAX_MESSAGE_CHARS: int = 2000
    MAX_CHUNKS: int = 2000  # per file
    RUN_TIMEOUT_SECONDS: int = 60  # max time for one answer


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
