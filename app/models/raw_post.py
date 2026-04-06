"""
RawPost model — an ingested social media post before AI processing.
"""

from datetime import datetime
from typing import TYPE_CHECKING, Optional

from sqlmodel import Field, Relationship, SQLModel, UniqueConstraint

if TYPE_CHECKING:
    from app.models.source import Source
    from app.models.account import Account
    from app.models.crisis_event import CrisisEvent


class RawPost(SQLModel, table=True):
    """Raw social media post ingested from a platform."""

    __tablename__ = "raw_posts"
    __table_args__ = (
        UniqueConstraint("source_id", "external_post_id", name="uq_raw_post_source_ext"),
    )

    id: Optional[int] = Field(default=None, primary_key=True)
    source_id: int = Field(foreign_key="sources.id", index=True)
    account_id: Optional[int] = Field(default=None, foreign_key="accounts.id", index=True)
    external_post_id: str = Field(max_length=500, description="Unique post ID from the platform")
    text: str = Field(description="Full post text content")
    url: Optional[str] = Field(default=None, max_length=1000, description="Direct URL to the post")
    created_at: Optional[datetime] = Field(
        default=None, description="Timestamp when post was created on the platform"
    )
    fetched_at: datetime = Field(
        default_factory=datetime.utcnow, description="Timestamp when post was ingested"
    )

    # ── Relationships ─────────────────────────────────────────
    source: Optional["Source"] = Relationship(back_populates="raw_posts")
    account: Optional["Account"] = Relationship(back_populates="raw_posts")
    crisis_event: Optional["CrisisEvent"] = Relationship(back_populates="raw_post")
