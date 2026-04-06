"""
Pydantic v2 response schemas for the crisis intelligence API.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any, Generic, Optional, TypeVar

from pydantic import BaseModel, Field

T = TypeVar("T")

class APIResponse(BaseModel, Generic[T]):
    """Standardized API response wrapper."""
    success: bool
    data: Optional[T] = None
    error: Optional[dict[str, Any]] = None


class LocationResponse(BaseModel):
    name: Optional[str] = None
    lat: Optional[float] = None
    lon: Optional[float] = None


class NGOResponse(BaseModel):
    id: int
    name: str


class EventResponse(BaseModel):
    """Response schema for a crisis event."""

    id: int
    raw_post_id: int
    urgency: str
    confidence: float
    is_aid_request: bool
    people_count: Optional[int] = None
    location: Optional[LocationResponse] = None
    categories: list[str] = Field(default_factory=list)
    ngos: list[NGOResponse] = Field(default_factory=list)
    need: Optional[str] = None
    additional_context: Optional[str] = None
    created_at: datetime


class CategoryCount(BaseModel):
    """A single row in the analytics category breakdown."""

    category: str
    count: int


class AnalyticsResponse(BaseModel):
    """Response schema for GET /analytics/categories."""

    categories: list[CategoryCount]
    total_events: int


class SearchResult(BaseModel):
    """A single semantic search result."""

    event_id: int
    text: str
    urgency: str
    confidence: float
    location_name: Optional[str] = None
    similarity: float


class SearchResponse(BaseModel):
    """Response schema for POST /search."""

    query: str
    results: list[SearchResult]
    count: int


class AlertResponse(BaseModel):
    """Response schema for an alert."""

    id: int
    user_id: int
    event_id: int
    sent_at: datetime
    status: str


class IngestResponse(BaseModel):
    """Response schema for POST /ingest."""

    raw_post_id: int
    is_relevant: bool
    event_id: Optional[int] = None
    alert_triggered: bool = False
    pipeline_result: dict[str, Any] = Field(default_factory=dict)


class RawPostResponse(BaseModel):
    """Response schema for POST /raw-post."""

    id: int
    source: str
    external_post_id: str
    fetched_at: datetime
