"""
FastAPI route definitions for the crisis intelligence API.
"""

from __future__ import annotations

import logging
from typing import Any

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, Field

from app.pipeline.pipeline import CrisisPipeline
from app.services.embedding_service import EmbeddingService
from app.services.chatbot_service import ChatbotService
from app.db.vector_store import VectorStore
from app.ingestion.ingestion_service import IngestionService
from app.config import settings

logger = logging.getLogger(__name__)

router = APIRouter()

# ── Shared instances (created once, reused across requests) ───
_pipeline: CrisisPipeline | None = None
_embedding_service: EmbeddingService | None = None
_vector_store: VectorStore | None = None
_chatbot_service: ChatbotService | None = None
_ingestion_service: IngestionService | None = None


def _get_pipeline() -> CrisisPipeline:
    global _pipeline
    if _pipeline is None:
        _pipeline = CrisisPipeline()
    return _pipeline


def _get_embedding_service() -> EmbeddingService:
    global _embedding_service
    if _embedding_service is None:
        _embedding_service = EmbeddingService()
    return _embedding_service


def _get_vector_store() -> VectorStore:
    global _vector_store
    if _vector_store is None:
        _vector_store = VectorStore()
    return _vector_store


def _get_chatbot_service() -> ChatbotService:
    global _chatbot_service
    if _chatbot_service is None:
        _chatbot_service = ChatbotService()
    return _chatbot_service


def _get_ingestion_service() -> IngestionService:
    global _ingestion_service
    if _ingestion_service is None:
        _ingestion_service = IngestionService()
    return _ingestion_service


# ── Request / Response models ─────────────────────────────────

class ProcessRequest(BaseModel):
    text: str = Field(..., min_length=1, description="Raw social media post text")


class ChatRequest(BaseModel):
    query: str = Field(..., min_length=1, description="User question for the crisis chatbot")


# ── Endpoints ─────────────────────────────────────────────────

@router.post("/process", summary="Process raw text through the crisis pipeline")
async def process_text(body: ProcessRequest) -> dict[str, Any]:
    """Run the full crisis intelligence pipeline on the input text.

    Classifies, extracts structured data, scores confidence, generates an
    embedding, and stores the result in Supabase.
    """
    try:
        result = _get_pipeline().process(body.text)
        return result
    except Exception as exc:
        logger.error("Pipeline processing error: %s", exc)
        raise HTTPException(status_code=500, detail=str(exc))


@router.get("/search", summary="Semantic search over crisis events")
async def search_events(
    query: str = Query(..., min_length=1, description="Search query"),
    top_k: int = Query(default=5, ge=1, le=50, description="Number of results"),
) -> dict[str, Any]:
    """Embed the *query* and retrieve the most similar crisis events
    using pgvector cosine similarity.
    """
    try:
        embedding = _get_embedding_service().get_embedding(query)
        results = _get_vector_store().search_similar(
            query_embedding=embedding,
            top_k=top_k,
        )
        return {"query": query, "results": results, "count": len(results)}
    except Exception as exc:
        logger.error("Search error: %s", exc)
        raise HTTPException(status_code=500, detail=str(exc))


@router.post("/chat", summary="RAG-powered crisis chatbot")
async def chat(body: ChatRequest) -> dict[str, Any]:
    """Answer a user question grounded in stored crisis event data (RAG).

    1. Embeds the query
    2. Retrieves the top matching events
    3. Generates a contextual response
    """
    try:
        result = _get_chatbot_service().chat(body.query)
        return result
    except Exception as exc:
        logger.error("Chat error: %s", exc)
        raise HTTPException(status_code=500, detail=str(exc))


@router.post("/ingest", summary="Trigger manual data ingestion")
async def ingest() -> dict[str, Any]:
    """Fetch latest posts from Reddit and Twitter, filter by crisis keywords,
    and process each through the crisis intelligence pipeline.

    Returns a summary with counts of processed, stored, skipped, and errored posts.
    """
    try:
        summary = _get_ingestion_service().run()
        return summary
    except Exception as exc:
        logger.error("Ingestion error: %s", exc)
        raise HTTPException(status_code=500, detail=str(exc))
