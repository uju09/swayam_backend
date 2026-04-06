"""
AidCategory model — enumeration of aid types (food, water, medicine, etc.).
"""

from typing import TYPE_CHECKING, Optional

from sqlmodel import Field, Relationship, SQLModel

if TYPE_CHECKING:
    from app.models.event_aid_map import EventAidMap
    from app.models.user_preferences import UserPreferences


class AidCategory(SQLModel, table=True):
    """Aid category (pre-populated: food, water, medicine, shelter, clothing, rescue, other)."""

    __tablename__ = "aid_categories"

    id: Optional[int] = Field(default=None, primary_key=True)
    name: str = Field(unique=True, index=True, max_length=50, description="Category name")

    # ── Relationships ─────────────────────────────────────────
    event_maps: list["EventAidMap"] = Relationship(back_populates="category")
    user_preferences: list["UserPreferences"] = Relationship(back_populates="category")


# Default categories to seed on first startup
DEFAULT_AID_CATEGORIES = [
    "food",
    "water",
    "medicine",
    "shelter",
    "clothing",
    "rescue",
    "other",
]
