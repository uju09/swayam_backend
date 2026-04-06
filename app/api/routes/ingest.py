"""
POST /ingest — full pipeline ingestion: raw post + AI pipeline + DB insertion.
"""

from __future__ import annotations

import logging
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, BackgroundTasks
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_session
from app.schemas.requests import IngestRequest, BulkIngestRequest
from app.schemas.responses import IngestResponse, APIResponse
from app.services.pipeline_service import PipelineService
from app.services.alert_service import AlertService
from app.repositories import crud
from app.ingestion.reddit_scraper import RedditScraper

logger = logging.getLogger(__name__)
router = APIRouter()

# Shared service instances (reused across requests)
_pipeline = PipelineService()
_alert_service = AlertService()


async def process_and_store_post(session: AsyncSession, body: IngestRequest) -> IngestResponse:
    """Core logic to run a single post through the pipeline and store in DB."""
    # ── 0. Stateless Keyword Filtering ────────────────────
    if body.config and body.config.keywords:
        if not any(k.lower() in body.text.lower() for k in body.config.keywords):
            return IngestResponse(
                raw_post_id=-1,
                is_relevant=False,
                pipeline_result={"message": "Skipped due to keyword filter"}
            )

    # ── 0.5 NGO Matching ──────────────────────────────────
    matched_ngos = []
    if body.config and body.config.ngo_names:
        matched_ngos = [
            ngo for ngo in body.config.ngo_names 
            if ngo.lower() in body.text.lower()
        ]

    # ── 1. Source + Account + RawPost ─────────────────────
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

    if not is_new:
        await session.commit()
        return IngestResponse(
            raw_post_id=raw_post.id,
            is_relevant=False,
            pipeline_result={"message": "Duplicate post — skipped"},
        )

    # ── 2. AI Pipeline ───────────────────────────────────
    pipeline_result = _pipeline.process_text(body.text)

    # ── 3. DB insertion if relevant ──────────────────────
    event_id = None
    alert_triggered = False

    if pipeline_result["is_relevant"]:
        # Location
        location_obj = None
        if pipeline_result.get("location"):
            location_obj = await crud.create_or_get_location(
                session,
                name=pipeline_result["location"],
                lat=pipeline_result.get("lat"),
                lon=pipeline_result.get("lon"),
            )

        # Crisis Event
        event = await crud.create_crisis_event(
            session,
            raw_post_id=raw_post.id,
            location_id=location_obj.id if location_obj else None,
            urgency=pipeline_result["urgency"],
            confidence=pipeline_result["confidence"],
            is_aid_request=pipeline_result["is_aid_request"],
            people_count=pipeline_result.get("people_count"),
            lat=pipeline_result.get("lat"),
            lon=pipeline_result.get("lon"),
        )
        event_id = event.id

        # Event Details
        await crud.create_event_details(
            session,
            event_id=event.id,
            need=pipeline_result.get("need"),
            additional_context=pipeline_result.get("additional_context"),
        )

        # Aid Categories
        if pipeline_result.get("categories"):
            await crud.assign_aid_categories(
                session,
                event_id=event.id,
                category_names=pipeline_result["categories"],
            )

        # NGOs (matching from config)
        if matched_ngos:
            await crud.assign_ngos_to_event(
                session,
                event_id=event.id,
                ngo_names=matched_ngos,
            )

        # Embedding
        if pipeline_result.get("embedding"):
            await crud.store_embedding(
                session,
                event_id=event.id,
                embedding=pipeline_result["embedding"],
            )

        # ── 4. Alert evaluation ──────────────────────────
        alert_ids = await _alert_service.evaluate_and_alert(
            session,
            event_id=event.id,
            urgency=pipeline_result["urgency"],
            confidence=pipeline_result["confidence"],
            categories=pipeline_result.get("categories"),
            location=pipeline_result.get("location"),
        )
        alert_triggered = len(alert_ids) > 0

    await session.commit()

    return IngestResponse(
        raw_post_id=raw_post.id,
        is_relevant=pipeline_result["is_relevant"],
        event_id=event_id,
        alert_triggered=alert_triggered,
        pipeline_result=pipeline_result,
    )


@router.post(
    "/ingest",
    response_model=APIResponse[IngestResponse],
    summary="Ingest a single social media post through the full AI pipeline",
)
async def ingest_post(
    body: IngestRequest,
    session: AsyncSession = Depends(get_session),
) -> APIResponse[IngestResponse]:
    try:
        res = await process_and_store_post(session, body)
        return APIResponse(success=True, data=res)
    except Exception as exc:
        await session.rollback()
        logger.error("Ingestion error: %s", exc, exc_info=True)
        return APIResponse(success=False, error={"code": "INTERNAL_ERROR", "message": str(exc)})


@router.post(
    "/ingest/bulk-reddit",
    response_model=APIResponse[dict[str, Any]],
    summary="Trigger bulk web scraping from Reddit and process through pipeline",
)
async def ingest_bulk_reddit(
    body: BulkIngestRequest,
    session: AsyncSession = Depends(get_session),
) -> APIResponse[dict[str, Any]]:
    scraper = RedditScraper(keywords=body.keywords, max_posts=body.limit)
    try:
        posts = await scraper.fetch()
    except Exception as exc:
        return APIResponse(success=False, error={"code": "SCRAPE_ERROR", "message": str(exc)})
        
    summary = {
        "fetched": len(posts),
        "processed": 0,
        "duplicate_or_irrelevant": 0,
        "errors": 0,
    }
    
    for p in posts:
        try:
            # Pass down the config so keyword/NGO filtering applies
            req = IngestRequest(**p, config=body.config)
            resp = await process_and_store_post(session, req)
            if resp.event_id:
                summary["processed"] += 1
            else:
                summary["duplicate_or_irrelevant"] += 1
        except Exception as exc:
            await session.rollback()
            logger.error("Error processing scraped post: %s", exc)
            summary["errors"] += 1
            
    return APIResponse(success=True, data=summary)
