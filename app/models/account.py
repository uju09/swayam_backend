"""
Account model — a user/author account on a specific social media source.
"""

from typing import TYPE_CHECKING, Optional

from sqlmodel import Field, Relationship, SQLModel

if TYPE_CHECKING:
    from app.models.source import Source
    from app.models.raw_post import RawPost


class Account(SQLModel, table=True):
    """Social media account linked to a Source platform."""

    __tablename__ = "accounts"

    id: Optional[int] = Field(default=None, primary_key=True)
    source_id: int = Field(foreign_key="sources.id", index=True)
    username: str = Field(max_length=200, description="Author username")
    external_id: Optional[str] = Field(
        default=None, max_length=200, description="Platform-specific user ID"
    )

    # ── Relationships ─────────────────────────────────────────
    source: Optional["Source"] = Relationship(back_populates="accounts")
    raw_posts: list["RawPost"] = Relationship(back_populates="account")
