"""
Location model — a resolved geographic location.
"""

from typing import TYPE_CHECKING, Optional

from sqlmodel import Field, Relationship, SQLModel, UniqueConstraint

if TYPE_CHECKING:
    from app.models.crisis_event import CrisisEvent


class Location(SQLModel, table=True):
    """Resolved geographic location with coordinates."""

    __tablename__ = "locations"
    __table_args__ = (
        UniqueConstraint("name", "lat", "lon", name="uq_location_name_coords"),
    )

    id: Optional[int] = Field(default=None, primary_key=True)
    name: str = Field(max_length=300, index=True, description="Location name")
    country: Optional[str] = Field(default=None, max_length=100, description="Country name")
    lat: Optional[float] = Field(default=None, description="Latitude")
    lon: Optional[float] = Field(default=None, description="Longitude")

    # ── Relationships ─────────────────────────────────────────
    crisis_events: list["CrisisEvent"] = Relationship(back_populates="location")
