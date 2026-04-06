"""
CrisisEvent model — a processed crisis event derived from a raw post.
"""

from datetime import datetime
from typing import TYPE_CHECKING, Optional

from sqlmodel import Field, Relationship, SQLModel

from app.models.event_ngo_map import EventNGOMap

if TYPE_CHECKING:
    from app.models.raw_post import RawPost
    from app.models.location import Location
    from app.models.event_aid_map import EventAidMap
    from app.models.event_details import EventDetails
    from app.models.embedding import EventEmbedding
    from app.models.alert import Alert


class CrisisEvent(SQLModel, table=True):
    """A classified and scored crisis event."""

    __tablename__ = "crisis_events"

    id: Optional[int] = Field(default=None, primary_key=True)
    raw_post_id: int = Field(foreign_key="raw_posts.id", unique=True, index=True)
    location_id: Optional[int] = Field(default=None, foreign_key="locations.id", index=True)
    urgency: str = Field(
        default="low", max_length=10, index=True,
        description="Urgency level: low, medium, high",
    )
    confidence: float = Field(default=0.0, description="Composite confidence score 0-1")
    is_aid_request: bool = Field(default=False, description="Whether this is an aid request")
    people_count: Optional[int] = Field(default=None, description="Estimated number of people affected")
    lat: Optional[float] = Field(default=None, description="Event latitude")
    lon: Optional[float] = Field(default=None, description="Event longitude")
    created_at: datetime = Field(
        default_factory=datetime.utcnow, description="Timestamp when event was created"
    )

    # ── Relationships ─────────────────────────────────────────
    raw_post: Optional["RawPost"] = Relationship(back_populates="crisis_event")
    location: Optional["Location"] = Relationship(back_populates="crisis_events")
    aid_categories: list["EventAidMap"] = Relationship(back_populates="event")
    details: Optional["EventDetails"] = Relationship(back_populates="event")
    embedding: Optional["EventEmbedding"] = Relationship(back_populates="event")
    alerts: list["Alert"] = Relationship(back_populates="event")
    ngos: list["User"] = Relationship(link_model=EventNGOMap)

