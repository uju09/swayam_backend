"""
EventDetails model — supplementary details for a crisis event.
"""

from typing import TYPE_CHECKING, Optional

from sqlmodel import Field, Relationship, SQLModel

if TYPE_CHECKING:
    from app.models.crisis_event import CrisisEvent


class EventDetails(SQLModel, table=True):
    """Extended details for a crisis event (need description, context)."""

    __tablename__ = "event_details"

    id: Optional[int] = Field(default=None, primary_key=True)
    event_id: int = Field(foreign_key="crisis_events.id", unique=True, index=True)
    need: Optional[str] = Field(default=None, description="Description of the need")
    additional_context: Optional[str] = Field(
        default=None, description="Extra information or context"
    )

    # ── Relationships ─────────────────────────────────────────
    event: Optional["CrisisEvent"] = Relationship(back_populates="details")
