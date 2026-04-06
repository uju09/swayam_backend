"""
Alert model — notification sent to a user about a crisis event.
"""

from datetime import datetime
from typing import TYPE_CHECKING, Optional

from sqlmodel import Field, Relationship, SQLModel

if TYPE_CHECKING:
    from app.models.user import User
    from app.models.crisis_event import CrisisEvent


class Alert(SQLModel, table=True):
    """Alert record — tracks notification delivery to users."""

    __tablename__ = "alerts"

    id: Optional[int] = Field(default=None, primary_key=True)
    user_id: int = Field(foreign_key="users.id", index=True)
    event_id: int = Field(foreign_key="crisis_events.id", index=True)
    sent_at: datetime = Field(
        default_factory=datetime.utcnow,
        description="Timestamp when the alert was sent",
    )
    status: str = Field(
        default="pending",
        max_length=20,
        description="Delivery status: pending, sent, failed",
    )

    # ── Relationships ─────────────────────────────────────────
    user: Optional["User"] = Relationship(back_populates="alerts")
    event: Optional["CrisisEvent"] = Relationship(back_populates="alerts")
