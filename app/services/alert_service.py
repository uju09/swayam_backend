"""
Alert service — evaluates whether an event should trigger alerts and simulates email delivery.
"""

from __future__ import annotations

import asyncio
import logging
from typing import Optional

import aiosmtplib
from email.message import EmailMessage

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.models.user import User
from app.models.user_preferences import UserPreferences
from app.repositories.crud import create_alert

logger = logging.getLogger(__name__)

# Urgency level ordering for comparison
_URGENCY_ORDER = {"low": 0, "medium": 1, "high": 2}


class AlertService:
    """Evaluate alert criteria and dispatch notifications."""

    def __init__(
        self,
        confidence_threshold: Optional[float] = None,
    ) -> None:
        self.threshold = confidence_threshold or settings.ALERT_CONFIDENCE_THRESHOLD

    def should_alert(self, urgency: str, confidence: float) -> bool:
        """Return True if the event meets alert criteria.

        Criteria:
            - urgency == "high"
            - confidence > threshold (default 0.75)
        """
        return urgency == "high" and confidence > self.threshold

    async def evaluate_and_alert(
        self,
        session: AsyncSession,
        event_id: int,
        urgency: str,
        confidence: float,
        categories: list[str] | None = None,
        location: str | None = None,
    ) -> list[int]:
        """Check alert criteria and create alerts for matching users.

        Returns a list of created alert IDs.
        """
        if not self.should_alert(urgency, confidence):
            return []

        # Find users whose preferences match this event
        users = await self._find_matching_users(
            session, urgency, categories, location
        )

        alert_ids: list[int] = []
        email_tasks = []
        for user in users:
            alert = await create_alert(session, user_id=user.id, event_id=event_id)
            alert.status = "sent"
            email_tasks.append(_send_email_async(user.email, event_id, urgency, confidence))
            alert_ids.append(alert.id)

        if email_tasks:
            await asyncio.gather(*email_tasks, return_exceptions=True)

        if not users:
            # No matching users — still log the event as alert-worthy
            logger.info(
                "Event %d met alert criteria but no matching users found", event_id
            )

        return alert_ids

    async def _find_matching_users(
        self,
        session: AsyncSession,
        urgency: str,
        categories: list[str] | None,
        location: str | None,
    ) -> list[User]:
        """Find users whose preferences match the event.

        If no preferences are configured, all users are eligible.
        """
        stmt = select(User)
        result = await session.execute(stmt)
        all_users = result.scalars().all()

        if not all_users:
            return []

        matched: list[User] = []
        for user in all_users:
            # Load preferences for this user
            pref_stmt = select(UserPreferences).where(
                UserPreferences.user_id == user.id
            )
            pref_result = await session.execute(pref_stmt)
            prefs = pref_result.scalars().all()

            if not prefs:
                # No preferences = receive all high-urgency alerts
                matched.append(user)
                continue

            for pref in prefs:
                urgency_ok = _URGENCY_ORDER.get(urgency, 0) >= _URGENCY_ORDER.get(
                    pref.min_urgency, 0
                )
                if urgency_ok:
                    matched.append(user)
                    break

        return matched


async def _send_email_async(
    to_email: str,
    event_id: int,
    urgency: str,
    confidence: float,
) -> None:
    """Send an asynchronous email alert using aiosmtplib."""
    logger.info(
        "📧 PREPARING ALERT EMAIL → %s | Event #%d | Urgency: %s | Confidence: %.2f",
        to_email,
        event_id,
        urgency,
        confidence,
    )

    if not settings.SMTP_USER or not settings.SMTP_PASSWORD:
        logger.warning("SMTP credentials not configured. Skipping real email dispatch.")
        return

    msg = EmailMessage()
    msg["From"] = settings.ALERT_FROM_EMAIL
    msg["To"] = to_email
    msg["Subject"] = f"[CRISIS ALERT] High Urgency Event #{event_id} Detected"
    msg.set_content(
        f"A new crisis event has been detected that matches your preferences.\n\n"
        f"Event ID: {event_id}\n"
        f"Urgency: {urgency.upper()}\n"
        f"Agent Confidence: {confidence:.2f}\n\n"
        f"Please check the dashboard for more details."
    )

    try:
        await aiosmtplib.send(
            msg,
            hostname=settings.SMTP_HOST,
            port=settings.SMTP_PORT,
            username=settings.SMTP_USER,
            password=settings.SMTP_PASSWORD,
            use_tls=False,
            start_tls=True,
        )
        logger.info("✅ Email successfully sent to %s", to_email)
    except Exception as exc:
        logger.error("❌ Failed to send email to %s: %s", to_email, exc)
