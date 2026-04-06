"""
Async database engine, session factory, and initialisation for SQLModel + pgvector.

Usage:
    - Call ``init_db()`` once at application startup (inside the FastAPI lifespan).
    - Use ``get_session()`` as a FastAPI dependency to obtain an ``AsyncSession``.
"""

from __future__ import annotations

import logging
from typing import AsyncGenerator

from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession
from sqlalchemy.orm import sessionmaker
from sqlmodel import SQLModel, text

from app.core.config import settings

logger = logging.getLogger(__name__)

# ── Async engine ──────────────────────────────────────────────
engine = create_async_engine(
    settings.DATABASE_URL,
    echo=False,
    future=True,
    pool_size=10,
    max_overflow=20,
)

# ── Session factory ───────────────────────────────────────────
async_session_factory = sessionmaker(
    engine,
    class_=AsyncSession,
    expire_on_commit=False,
)


async def init_db() -> None:
    """Create the pgvector extension and all SQLModel tables.

    This is **idempotent** — safe to call on every startup.
    Gracefully handles connection failures so the app can start without a live DB.
    """
    try:
        async with engine.begin() as conn:
            # Enable pgvector extension (requires superuser or rds_superuser)
            await conn.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
            logger.info("pgvector extension ensured")

            # Create all tables defined by SQLModel metadata
            await conn.run_sync(SQLModel.metadata.create_all)
            logger.info("All database tables created / verified")
    except Exception as exc:
        logger.warning(
            "⚠️  Database initialisation failed (server will start but DB "
            "endpoints won't work until the connection is fixed): %s",
            exc,
        )


async def get_session() -> AsyncGenerator[AsyncSession, None]:
    """FastAPI dependency — yields an async DB session and closes it after use."""
    async with async_session_factory() as session:
        try:
            yield session
        finally:
            await session.close()
