"""
EventNGOMap model — many-to-many relationship between CrisisEvent and User (role=NGO).
"""

from typing import Optional
from sqlmodel import Field, SQLModel, UniqueConstraint


class EventNGOMap(SQLModel, table=True):
    """Mapping between a CrisisEvent and a User with role 'NGO'."""

    __tablename__ = "event_ngo_map"
    __table_args__ = (UniqueConstraint("event_id", "user_id"),)

    id: Optional[int] = Field(default=None, primary_key=True)
    event_id: int = Field(foreign_key="crisis_events.id", ondelete="CASCADE", index=True)
    user_id: int = Field(foreign_key="users.id", ondelete="CASCADE", index=True)
