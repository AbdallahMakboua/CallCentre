"""Async database engine and session factory — stub."""
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import DeclarativeBase

# Engine and session are configured at startup via settings.DATABASE_URL
engine = None  # type: ignore[assignment]
async_session_factory: async_sessionmaker[AsyncSession] | None = None


class Base(DeclarativeBase):
    """Declarative base for all ORM models."""

    pass
