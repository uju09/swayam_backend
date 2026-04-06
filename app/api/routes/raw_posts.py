"""
POST /raw-post — store a raw social media post without AI processing.
"""

from __future__ import annotations

import logging

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_session
from app.schemas.requests import RawPostCreate
from app.schemas.responses import RawPostResponse
from app.repositories import crud

logger = logging.getLogger(__name__)
router = APIRouter()


@router.post(
    "/raw-post",
    response_model=RawPostResponse,
    summary="Store a raw social media post (no pipeline processing)",
)
async def create_raw_post(
    body: RawPostCreate,
    session: AsyncSession = Depends(get_session),
) -> RawPostResponse:
    """Insert a raw post into the database without running the AI pipeline.

    Useful for batch ingestion where processing happens asynchronously.
    """
    try:
        source = await crud.create_source(session, name=body.source)
        account = await crud.create_account(
            session,
            source_id=source.id,
            username=body.username,
            external_id=body.external_id,
        )
        raw_post, is_new = await crud.create_raw_post(
            session,
            source_id=source.id,
            external_post_id=body.external_post_id,
            text=body.text,
            account_id=account.id,
            url=body.url,
            created_at=body.created_at,
        )

        await session.commit()

        return RawPostResponse(
            id=raw_post.id,
            source=body.source,
            external_post_id=raw_post.external_post_id,
            fetched_at=raw_post.fetched_at,
        )

    except Exception as exc:
        await session.rollback()
        logger.error("Raw post creation error: %s", exc)
        raise HTTPException(status_code=500, detail=str(exc))
