"""
POST /search — semantic search over crisis events using pgvector embeddings.
"""

from __future__ import annotations

import logging

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_session
from app.schemas.requests import SearchRequest
from app.schemas.responses import SearchResponse, SearchResult, APIResponse
from app.services.embedding_service import EmbeddingService
from app.repositories import crud

logger = logging.getLogger(__name__)
router = APIRouter()

_embedding_service = EmbeddingService()


@router.post(
    "/search",
    response_model=APIResponse[SearchResponse],
    summary="Semantic search over crisis events",
)
async def semantic_search(
    body: SearchRequest,
    session: AsyncSession = Depends(get_session),
) -> APIResponse[SearchResponse]:
    """Embed the query and retrieve the most similar crisis events
    using pgvector cosine similarity.
    """
    try:
        # Generate query embedding
        query_embedding = _embedding_service.get_embedding(body.query)

        # Vector search
        results = await crud.get_similar_events(
            session,
            query_embedding=query_embedding,
            top_k=body.top_k,
        )

        search_results = [
            SearchResult(
                event_id=row["event_id"],
                text=row["text"],
                urgency=row["urgency"],
                confidence=row["confidence"],
                location_name=row.get("location_name"),
                similarity=row["similarity"],
            )
            for row in results
        ]

        resp = SearchResponse(
            query=body.query,
            results=search_results,
            count=len(search_results),
        )

        return APIResponse(success=True, data=resp)

    except Exception as exc:
        logger.error("Search error: %s", exc)
        return APIResponse(success=False, error={"code": "SEARCH_ERROR", "message": str(exc)})
