"""
POST /alerts — manually trigger an alert.
"""

from __future__ import annotations

import logging

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_session
from app.schemas.requests import AlertCreate
from app.schemas.responses import AlertResponse, APIResponse
from app.repositories import crud

logger = logging.getLogger(__name__)
router = APIRouter()


@router.post(
    "/alerts",
    response_model=APIResponse[AlertResponse],
    summary="Create an alert for a user about a crisis event",
)
async def create_alert(
    body: AlertCreate,
    session: AsyncSession = Depends(get_session),
) -> APIResponse[AlertResponse]:
    """Manually trigger an alert record linking a user to a crisis event."""
    try:
        alert = await crud.create_alert(
            session,
            user_id=body.user_id,
            event_id=body.event_id,
            status="sent",
        )
        await session.commit()

        resp = AlertResponse(
            id=alert.id,
            user_id=alert.user_id,
            event_id=alert.event_id,
            sent_at=alert.sent_at,
            status=alert.status,
        )
        return APIResponse(success=True, data=resp)

    except Exception as exc:
        await session.rollback()
        logger.error("Alert creation error: %s", exc)
        return APIResponse(success=False, error={"code": "ALERT_ERROR", "message": str(exc)})
