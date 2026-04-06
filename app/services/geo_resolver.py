"""
Geo-resolution service: convert location text → coordinates + precision.

Uses the OpenStreetMap Nominatim API (free, no key required).
Falls back gracefully when the location cannot be resolved.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Optional

import httpx

logger = logging.getLogger(__name__)

_NOMINATIM_URL = "https://nominatim.openstreetmap.org/search"
_USER_AGENT = "CrisisIntelligencePipeline/1.0"


@dataclass
class GeoResult:
    """Resolved geographic information."""
    coordinates: Optional[list[float]] = None  # [lat, lon] or None
    location_precision: str = "low"            # "high" | "medium" | "low"


class GeoResolver:
    """Resolve a textual location to geographic coordinates using
    OpenStreetMap Nominatim.

    Precision heuristic:
    - high   → OSM class is "place" or "boundary" with a match
    - medium → any OSM result returned
    - low    → no result / lookup failed / vague input
    """

    # Locations that are too vague to be useful
    _VAGUE_LOCATIONS = {
        None, "", "unknown", "n/a", "none", "unspecified",
        "here", "there", "nearby", "somewhere",
    }

    def resolve(self, location: Optional[str]) -> GeoResult:
        """Resolve *location* text to coordinates and a precision level."""
        if location is None or location.strip().lower() in self._VAGUE_LOCATIONS:
            return GeoResult(coordinates=None, location_precision="low")

        try:
            with httpx.Client(timeout=10.0) as client:
                resp = client.get(
                    _NOMINATIM_URL,
                    params={
                        "q": location,
                        "format": "json",
                        "limit": 1,
                        "addressdetails": 1,
                    },
                    headers={"User-Agent": _USER_AGENT},
                )
                resp.raise_for_status()
                data = resp.json()

            if not data:
                logger.info("No geo results for location: %s", location)
                return GeoResult(coordinates=None, location_precision="low")

            top = data[0]
            lat = float(top["lat"])
            lon = float(top["lon"])
            osm_class = top.get("class", "")

            # Determine precision based on OSM class
            if osm_class in ("place", "boundary"):
                precision = "high"
            else:
                precision = "medium"

            return GeoResult(
                coordinates=[lat, lon],
                location_precision=precision,
            )

        except Exception as exc:
            logger.warning("Geo-resolution failed for '%s': %s", location, exc)
            return GeoResult(coordinates=None, location_precision="low")

    @staticmethod
    def precision_to_score(precision: str) -> float:
        """Convert a precision label to a numeric score for the scorer."""
        return {"high": 1.0, "medium": 0.6, "low": 0.2}.get(precision, 0.0)
