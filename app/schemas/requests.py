"""
Pydantic v2 request schemas for the crisis intelligence API.
"""

from __future__ import annotations

from datetime import datetime
from typing import Optional

from pydantic import BaseModel, Field


class IngestConfig(BaseModel):
    """Configuration for ingestion filtering and mapping."""

    keywords: list[str] = Field(default_factory=list, description="Stateless keywords to filter on")
    ngo_names: list[str] = Field(default_factory=list, description="NGO names to match and assign")


class IngestRequest(BaseModel):
    """Request body for POST /ingest — ingest and process a social media post."""

    source: str = Field(
        ..., min_length=1, max_length=100,
        description="Source platform name (e.g. 'reddit', 'twitter')",
    )
    username: str = Field(default="anonymous", max_length=200, description="Author username")
    external_id: Optional[str] = Field(default=None, description="Platform-specific user ID")
    external_post_id: str = Field(..., min_length=1, description="Unique post ID from the platform")
    text: str = Field(..., min_length=1, description="Post text content")
    url: Optional[str] = Field(default=None, description="Direct URL to the post")
    created_at: Optional[datetime] = Field(default=None, description="Post creation timestamp")
    config: Optional[IngestConfig] = Field(default_factory=IngestConfig, description="Dynamic ingestion configuration")


class BulkIngestRequest(BaseModel):
    """Request body for POST /ingest/bulk-reddit — bulk scrape based on keywords."""
    
    keywords: list[str] = Field(
        default_factory=list, 
        description="Keywords to scrape for (e.g., ['earthquake', 'explosion']). If empty, falls back to default crisis subreddits."
    )
    limit: int = Field(default=30, ge=1, le=100, description="Max total posts to scrape")
    config: Optional[IngestConfig] = Field(default_factory=IngestConfig, description="Dynamic ingestion configuration")



class RawPostCreate(BaseModel):
    """Request body for POST /raw-post — store raw post only (no pipeline)."""

    source: str = Field(..., min_length=1, max_length=100)
    username: str = Field(default="anonymous", max_length=200)
    external_id: Optional[str] = Field(default=None)
    external_post_id: str = Field(..., min_length=1)
    text: str = Field(..., min_length=1)
    url: Optional[str] = Field(default=None)
    created_at: Optional[datetime] = Field(default=None)


class EventCreate(BaseModel):
    """Request body for POST /event — manually insert a processed crisis event."""

    raw_post_id: int = Field(..., description="FK to an existing raw_post")
    location_name: Optional[str] = Field(default=None)
    country: Optional[str] = Field(default=None)
    lat: Optional[float] = Field(default=None)
    lon: Optional[float] = Field(default=None)
    urgency: str = Field(default="low", pattern="^(low|medium|high)$")
    confidence: float = Field(default=0.0, ge=0.0, le=1.0)
    is_aid_request: bool = Field(default=False)
    people_count: Optional[int] = Field(default=None, ge=0)
    need: Optional[str] = Field(default=None)
    additional_context: Optional[str] = Field(default=None)
    categories: list[str] = Field(default_factory=list, description="Aid category names")
    embedding: Optional[list[float]] = Field(default=None, description="384-d embedding vector")


class AlertCreate(BaseModel):
    """Request body for POST /alerts — trigger an alert for a user."""

    user_id: int = Field(..., description="FK to an existing user")
    event_id: int = Field(..., description="FK to an existing crisis event")


class SearchRequest(BaseModel):
    """Request body for POST /search — semantic search over crisis events."""

    query: str = Field(..., min_length=1, description="Search query text")
    top_k: int = Field(default=5, ge=1, le=50, description="Number of results")


class UserCreate(BaseModel):
    """Request body for creating a new user."""

    email: str = Field(..., max_length=320)
    name: str = Field(..., max_length=200)
    role: str = Field(default="VOLUNTEER", pattern="^(NGO|GOV|VOLUNTEER)$")
