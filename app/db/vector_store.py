"""
Vector store operations against NeonDB (postgres + pgvector) using SQLAlchemy.

Uses raw SQL via the async engine — no Supabase SDK required.
"""

from __future__ import annotations

import logging
from typing import Any, Optional

from sqlalchemy import text

from app.core.database import engine

logger = logging.getLogger(__name__)


class VectorStore:
    """Insert and search crisis events using pgvector cosine similarity."""

    TABLE = "crisis_events"

    # ── Insert ────────────────────────────────────────────────
    async def insert_event(
        self,
        text_content: str,
        location: Optional[str],
        need: Optional[str],
        urgency: str,
        event_type: str,
        confidence: float,
        embedding: list[float],
        is_aid_request: bool = False,
        people_count: Optional[int] = None,
        additional_context: Optional[str] = None,
        coordinates: Optional[list[float]] = None,
    ) -> dict[str, Any]:
        """Insert a processed crisis event into NeonDB.

        Returns the inserted row data.
        """
        latitude = coordinates[0] if coordinates and len(coordinates) == 2 else None
        longitude = coordinates[1] if coordinates and len(coordinates) == 2 else None

        stmt = text(
            f"""
            INSERT INTO {self.TABLE}
                (text, location, need, urgency, type, confidence, embedding,
                 is_aid_request, people_count, additional_context, latitude, longitude)
            VALUES
                (:text, :location, :need, :urgency, :type, :confidence, :embedding::vector,
                 :is_aid_request, :people_count, :additional_context, :latitude, :longitude)
            RETURNING *
            """
        )
        params = {
            "text": text_content,
            "location": location,
            "need": need,
            "urgency": urgency,
            "type": event_type,
            "confidence": confidence,
            "embedding": str(embedding),
            "is_aid_request": is_aid_request,
            "people_count": people_count,
            "additional_context": additional_context,
            "latitude": latitude,
            "longitude": longitude,
        }

        try:
            async with engine.begin() as conn:
                result = await conn.execute(stmt, params)
                row = result.mappings().first()
                logger.info("Inserted crisis event into %s", self.TABLE)
                return dict(row) if row else params
        except Exception as exc:
            logger.error("Failed to insert event: %s", exc)
            raise

    # ── Semantic search ───────────────────────────────────────
    async def search_similar(
        self,
        query_embedding: list[float],
        top_k: int = 5,
    ) -> list[dict[str, Any]]:
        """Return the *top_k* most similar crisis events via cosine distance.

        Requires a pgvector SQL function ``match_crisis_events`` on NeonDB:

        ```sql
        create or replace function match_crisis_events(
            query_embedding vector(384),
            match_count int default 5
        ) returns table (
            id bigint, text text, location text, need text, urgency text,
            type text, confidence float, is_aid_request boolean,
            people_count int, additional_context text,
            latitude float, longitude float, similarity float
        ) language sql stable as $$
            select
                id, text, location, need, urgency, type, confidence,
                is_aid_request, people_count, additional_context,
                latitude, longitude,
                1 - (embedding <=> query_embedding) as similarity
            from crisis_events
            order by embedding <=> query_embedding
            limit match_count;
        $$;
        ```
        """
        stmt = text(
            "SELECT * FROM match_crisis_events("
            "  query_embedding => :embedding::vector,"
            "  match_count => :top_k"
            ")"
        )
        try:
            async with engine.begin() as conn:
                result = await conn.execute(
                    stmt, {"embedding": str(query_embedding), "top_k": top_k}
                )
                return [dict(row) for row in result.mappings()]
        except Exception as exc:
            logger.error("Vector search failed: %s", exc)
            raise
