"""
FastAPI application entry point for the AI Crisis Intelligence Pipeline.

Wires up the async database lifecycle, seeds default data, and registers
all API route sub-modules.
"""

from contextlib import asynccontextmanager
import logging

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

# Import all models so SQLModel.metadata is fully populated before init_db()
import app.models  # noqa: F401

from app.core.database import init_db, async_session_factory
from app.api.routes import api_router
from app.repositories.crud import seed_aid_categories, seed_default_sources

# ── Logging ───────────────────────────────────────────────────
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s  %(levelname)-8s  %(name)s  %(message)s",
)
logger = logging.getLogger(__name__)


# ── Lifespan (startup / shutdown hooks) ───────────────────────
@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("🚀 Crisis Intelligence Pipeline starting up …")

    # Create tables + pgvector extension
    await init_db()

    # Seed default data (silently skips if DB is unavailable)
    try:
        async with async_session_factory() as session:
            await seed_aid_categories(session)
            await seed_default_sources(session)
        logger.info("✅ Database initialised and seed data verified")
    except Exception as exc:
        logger.warning("⚠️  Seed data skipped (DB unavailable): %s", exc)
    yield
    logger.info("🛑 Crisis Intelligence Pipeline shutting down …")


# ── App ───────────────────────────────────────────────────────
app = FastAPI(
    title="AI Crisis Intelligence Pipeline",
    description=(
        "Ingest social-media text, classify disaster relevance, extract "
        "structured crisis data, compute confidence scores, store in "
        "PostgreSQL with pgvector, and support semantic search & alerts."
    ),
    version="2.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Mount all API routes
app.include_router(api_router, prefix="/api")


@app.get("/", tags=["health"])
async def root():
    """Health-check endpoint."""
    return {"status": "ok", "service": "AI Crisis Intelligence Pipeline", "version": "2.0.0"}
