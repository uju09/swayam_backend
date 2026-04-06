"""
EventAidMap model — many-to-many link between CrisisEvent and AidCategory.
"""

from typing import TYPE_CHECKING, Optional

from sqlmodel import Field, Relationship, SQLModel, UniqueConstraint

if TYPE_CHECKING:
    from app.models.crisis_event import CrisisEvent
    from app.models.aid_category import AidCategory


class EventAidMap(SQLModel, table=True):
    """Junction table linking crisis events to aid categories."""

    __tablename__ = "event_aid_map"
    __table_args__ = (
        UniqueConstraint("event_id", "category_id", name="uq_event_aid"),
    )

    id: Optional[int] = Field(default=None, primary_key=True)
    event_id: int = Field(foreign_key="crisis_events.id", index=True)
    category_id: int = Field(foreign_key="aid_categories.id", index=True)

    # ── Relationships ─────────────────────────────────────────
    event: Optional["CrisisEvent"] = Relationship(back_populates="aid_categories")
    category: Optional["AidCategory"] = Relationship(back_populates="event_maps")
