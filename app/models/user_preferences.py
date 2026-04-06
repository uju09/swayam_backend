"""
UserPreferences model — alert subscription preferences for a user.
"""

from typing import TYPE_CHECKING, Optional

from sqlmodel import Field, Relationship, SQLModel

if TYPE_CHECKING:
    from app.models.user import User
    from app.models.aid_category import AidCategory


class UserPreferences(SQLModel, table=True):
    """User preference for receiving alerts filtered by category, urgency, and location."""

    __tablename__ = "user_preferences"

    id: Optional[int] = Field(default=None, primary_key=True)
    user_id: int = Field(foreign_key="users.id", index=True)
    category_id: Optional[int] = Field(default=None, foreign_key="aid_categories.id", index=True)
    min_urgency: str = Field(
        default="high",
        max_length=10,
        description="Minimum urgency level to trigger alerts: low, medium, high",
    )
    location: Optional[str] = Field(
        default=None, max_length=300, description="Preferred location filter"
    )

    # ── Relationships ─────────────────────────────────────────
    user: Optional["User"] = Relationship(back_populates="preferences")
    category: Optional["AidCategory"] = Relationship(back_populates="user_preferences")
