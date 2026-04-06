"""
POST /event — manual event creation.
GET  /events — filtered event listing.
"""

from __future__ import annotations

import logging
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_session
from app.schemas.requests import EventCreate
from app.schemas.responses import EventResponse, APIResponse, LocationResponse, NGOResponse
from app.repositories import crud

logger = logging.getLogger(__name__)
router = APIRouter()


@router.post(
    "/event",
    response_model=APIResponse[EventResponse],
    summary="Manually create a processed crisis event",
)
async def create_event(
    body: EventCreate,
    session: AsyncSession = Depends(get_session),
) -> APIResponse[EventResponse]:
    """Insert a pre-processed crisis event directly (bypasses the AI pipeline)."""
    try:
        # Location
        location_obj = None
        if body.location_name:
            location_obj = await crud.create_or_get_location(
                session,
                name=body.location_name,
                lat=body.lat,
                lon=body.lon,
                country=body.country,
            )

        # Crisis Event
        event = await crud.create_crisis_event(
            session,
            raw_post_id=body.raw_post_id,
            location_id=location_obj.id if location_obj else None,
            urgency=body.urgency,
            confidence=body.confidence,
            is_aid_request=body.is_aid_request,
            people_count=body.people_count,
            lat=body.lat,
            lon=body.lon,
        )

        # Event Details
        if body.need or body.additional_context:
            await crud.create_event_details(
                session,
                event_id=event.id,
                need=body.need,
                additional_context=body.additional_context,
            )

        # Aid Categories
        if body.categories:
            await crud.assign_aid_categories(
                session, event_id=event.id, category_names=body.categories
            )

        # Embedding
        if body.embedding:
            await crud.store_embedding(
                session, event_id=event.id, embedding=body.embedding
            )

        await session.commit()

        event_resp = EventResponse(
            id=event.id,
            raw_post_id=event.raw_post_id,
            location=LocationResponse(name=body.location_name, lat=body.lat, lon=body.lon) if body.location_name else None,
            urgency=event.urgency,
            confidence=event.confidence,
            is_aid_request=event.is_aid_request,
            people_count=event.people_count,
            categories=body.categories,
            ngos=[],
            need=body.need,
            additional_context=body.additional_context,
            created_at=event.created_at,
        )
        return APIResponse(success=True, data=event_resp)

    except Exception as exc:
        await session.rollback()
        logger.error("Event creation error: %s", exc)
        return APIResponse(success=False, error={"code": "CREATE_ERROR", "message": str(exc)})


@router.get(
    "/events/{event_id}",
    response_model=APIResponse[EventResponse],
    summary="Get a specific crisis event by ID"
)
async def get_event(
    event_id: int,
    session: AsyncSession = Depends(get_session)
) -> APIResponse[EventResponse]:
    try:
        from app.models.crisis_event import CrisisEvent
        from sqlalchemy import select as sa_select

        stmt = sa_select(CrisisEvent).where(CrisisEvent.id == event_id)
        result = await session.execute(stmt)
        event = result.scalar_one_or_none()
        
        if not event:
            return APIResponse(success=False, error={"code": "NOT_FOUND", "message": "Event not found"})

        # We can reuse the same loading logic, or use a helper. 
        # For brevity, let's load what we need.
        loc_obj = None
        if event.location_id:
            from app.models.location import Location
            loc_stmt = sa_select(Location).where(Location.id == event.location_id)
            loc_res = await session.execute(loc_stmt)
            loc = loc_res.scalar_one_or_none()
            if loc:
                loc_obj = LocationResponse(name=loc.name, lat=loc.lat, lon=loc.lon)

        # Categories
        from app.models.event_aid_map import EventAidMap
        from app.models.aid_category import AidCategory
        cat_stmt = (
            sa_select(AidCategory.name)
            .join(EventAidMap, EventAidMap.category_id == AidCategory.id)
            .where(EventAidMap.event_id == event.id)
        )
        cat_result = await session.execute(cat_stmt)
        cat_names = [row[0] for row in cat_result.all()]

        # NGOs
        from app.models.event_ngo_map import EventNGOMap
        from app.models.user import User
        ngo_stmt = (
            sa_select(User.id, User.name)
            .join(EventNGOMap, EventNGOMap.user_id == User.id)
            .where(EventNGOMap.event_id == event.id)
            .where(User.role == "NGO")
        )
        ngo_result = await session.execute(ngo_stmt)
        ngo_list = [NGOResponse(id=row.id, name=row.name) for row in ngo_result.all()]

        # Need/Context
        from app.models.event_details import EventDetails
        det_stmt = sa_select(EventDetails).where(EventDetails.event_id == event.id)
        det_result = await session.execute(det_stmt)
        details = det_result.scalar_one_or_none()

        event_resp = EventResponse(
            id=event.id,
            raw_post_id=event.raw_post_id,
            location=loc_obj,
            urgency=event.urgency,
            confidence=event.confidence,
            is_aid_request=event.is_aid_request,
            people_count=event.people_count,
            categories=cat_names,
            ngos=ngo_list,
            need=details.need if details else None,
            additional_context=details.additional_context if details else None,
            created_at=event.created_at,
        )
        
        return APIResponse(success=True, data=event_resp)

    except Exception as exc:
        logger.error("Event fetch error: %s", exc)
        return APIResponse(success=False, error={"code": "FETCH_ERROR", "message": str(exc)})


@router.get(
    "/events",
    response_model=APIResponse[list[EventResponse]],
    summary="List crisis events with optional filters",
)
async def list_events(
    urgency: Optional[str] = Query(default=None, pattern="^(low|medium|high)$"),
    category: Optional[str] = Query(default=None),
    location: Optional[str] = Query(default=None),
    ngo: Optional[str] = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    session: AsyncSession = Depends(get_session),
) -> APIResponse[list[EventResponse]]:
    """Fetch crisis events filtered by urgency, category, or location."""
    try:
        events = await crud.get_events(
            session,
            urgency=urgency,
            category=category,
            location=location,
            ngo=ngo,
            limit=limit,
            offset=offset,
        )

        results: list[EventResponse] = []
        for event in events:
            # Resolve location name
            loc_obj = None
            if event.location_id:
                from app.models.location import Location
                from sqlalchemy import select as sa_select

                loc_stmt = sa_select(Location).where(Location.id == event.location_id)
                loc_result = await session.execute(loc_stmt)
                loc = loc_result.scalar_one_or_none()
                if loc:
                    loc_obj = LocationResponse(name=loc.name, lat=loc.lat, lon=loc.lon)

            # Resolve categories
            from app.models.event_aid_map import EventAidMap
            from app.models.aid_category import AidCategory
            from sqlalchemy import select as sa_select

            cat_stmt = (
                sa_select(AidCategory.name)
                .join(EventAidMap, EventAidMap.category_id == AidCategory.id)
                .where(EventAidMap.event_id == event.id)
            )
            cat_result = await session.execute(cat_stmt)
            cat_names = [row[0] for row in cat_result.all()]
            
            # Resolve NGOs
            from app.models.event_ngo_map import EventNGOMap
            from app.models.user import User

            ngo_stmt = (
                sa_select(User.id, User.name)
                .join(EventNGOMap, EventNGOMap.user_id == User.id)
                .where(EventNGOMap.event_id == event.id)
                .where(User.role == "NGO")
            )
            ngo_result = await session.execute(ngo_stmt)
            ngo_list = [NGOResponse(id=row.id, name=row.name) for row in ngo_result.all()]

            # Resolve need
            from app.models.event_details import EventDetails
            det_stmt = sa_select(EventDetails).where(EventDetails.event_id == event.id)
            det_result = await session.execute(det_stmt)
            details = det_result.scalar_one_or_none()

            results.append(
                EventResponse(
                    id=event.id,
                    raw_post_id=event.raw_post_id,
                    location=loc_obj,
                    urgency=event.urgency,
                    confidence=event.confidence,
                    is_aid_request=event.is_aid_request,
                    people_count=event.people_count,
                    categories=cat_names,
                    ngos=ngo_list,
                    need=details.need if details else None,
                    additional_context=details.additional_context if details else None,
                    created_at=event.created_at,
                )
            )

        return APIResponse(success=True, data=results)

    except Exception as exc:
        logger.error("Event listing error: %s", exc)
        return APIResponse(success=False, error={"code": "LIST_ERROR", "message": str(exc)})
