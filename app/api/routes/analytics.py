"""
GET /analytics/categories — category-wise event count breakdown.
"""

from __future__ import annotations

import logging

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_session
from app.schemas.responses import AnalyticsResponse, CategoryCount
from app.repositories import crud

logger = logging.getLogger(__name__)
router = APIRouter()


@router.get(
    "/analytics/categories",
    response_model=AnalyticsResponse,
    summary="Get event counts per aid category",
)
async def category_analytics(
    session: AsyncSession = Depends(get_session),
) -> AnalyticsResponse:
    """Return the number of crisis events associated with each aid category."""
    try:
        rows = await crud.get_category_counts(session)
        total = await crud.get_total_events_count(session)

        categories = [
            CategoryCount(category=row["category"], count=row["count"])
            for row in rows
        ]

        return AnalyticsResponse(categories=categories, total_events=total)

    except Exception as exc:
        logger.error("Analytics error: %s", exc)
        raise HTTPException(status_code=500, detail=str(exc))
