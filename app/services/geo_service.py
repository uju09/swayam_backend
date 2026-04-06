"""
Geo service — thin wrapper around the existing GeoResolver for consistent module naming.
"""

from __future__ import annotations

import logging
from typing import Any, Optional

from app.services.geo_resolver import GeoResolver

logger = logging.getLogger(__name__)


class GeoService:
    """Resolve textual locations to coordinates using OpenStreetMap Nominatim."""

    def __init__(self) -> None:
        self._resolver = GeoResolver()

    def resolve(self, location: Optional[str]) -> dict[str, Any]:
        """Resolve a location string to lat/lon + precision level.

        Returns:
            {
                "lat": float | None,
                "lon": float | None,
                "precision": str,  # "high" | "medium" | "low"
            }
        """
        geo_result = self._resolver.resolve(location)
        lat = geo_result.coordinates[0] if geo_result.coordinates else None
        lon = geo_result.coordinates[1] if geo_result.coordinates else None
        return {
            "lat": lat,
            "lon": lon,
            "precision": geo_result.location_precision,
        }
