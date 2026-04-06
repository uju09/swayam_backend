"""
User model — system users (NGO, GOV, VOLUNTEER).
"""

from typing import TYPE_CHECKING, Optional

from sqlmodel import Field, Relationship, SQLModel

from app.models.event_ngo_map import EventNGOMap

if TYPE_CHECKING:
    from app.models.alert import Alert
    from app.models.user_preferences import UserPreferences


class User(SQLModel, table=True):
    """An application user who can receive alerts and set preferences."""

    __tablename__ = "users"

    id: Optional[int] = Field(default=None, primary_key=True)
    email: str = Field(unique=True, index=True, max_length=320, description="User email")
    name: str = Field(max_length=200, description="Full name")
    role: str = Field(
        default="VOLUNTEER",
        max_length=20,
        description="User role: NGO, GOV, or VOLUNTEER",
    )

    # ── Relationships ─────────────────────────────────────────
    alerts: list["Alert"] = Relationship(back_populates="user")
    preferences: list["UserPreferences"] = Relationship(back_populates="user")
    events: list["CrisisEvent"] = Relationship(link_model=EventNGOMap)

