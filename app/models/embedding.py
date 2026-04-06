"""
EventEmbedding model — stores a 384-d pgvector embedding for a crisis event.

Uses a raw ``Column`` with the pgvector ``Vector`` type since SQLModel does
not natively support custom column types.
"""

from typing import TYPE_CHECKING, Optional

from pgvector.sqlalchemy import Vector
from sqlalchemy import Column
from sqlmodel import Field, Relationship, SQLModel

if TYPE_CHECKING:
    from app.models.crisis_event import CrisisEvent

EMBEDDING_DIM = 384


class EventEmbedding(SQLModel, table=True):
    """384-dimensional embedding vector linked 1:1 to a CrisisEvent."""

    __tablename__ = "event_embeddings"

    event_id: int = Field(
        foreign_key="crisis_events.id",
        primary_key=True,
        description="PK and FK to CrisisEvent",
    )
    embedding: list[float] = Field(
        sa_column=Column(Vector(EMBEDDING_DIM), nullable=False),
        description="384-d dense embedding vector",
    )

    # ── Relationships ─────────────────────────────────────────
    event: Optional["CrisisEvent"] = Relationship(back_populates="embedding")
