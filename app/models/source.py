"""
Source model — represents a social media platform (e.g. Reddit, Twitter/X).
"""

from typing import TYPE_CHECKING, Optional

from sqlmodel import Field, Relationship, SQLModel

if TYPE_CHECKING:
    from app.models.account import Account
    from app.models.raw_post import RawPost


class Source(SQLModel, table=True):
    """Social media platform source."""

    __tablename__ = "sources"

    id: Optional[int] = Field(default=None, primary_key=True)
    name: str = Field(unique=True, index=True, max_length=100, description="Platform name")
    base_url: Optional[str] = Field(default=None, max_length=500, description="Platform base URL")

    # ── Relationships ─────────────────────────────────────────
    accounts: list["Account"] = Relationship(back_populates="source")
    raw_posts: list["RawPost"] = Relationship(back_populates="source")
