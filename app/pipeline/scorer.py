"""
Confidence scorer combining classifier confidence, extraction quality,
and location precision into a composite score with verification level.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass
class ScoreResult:
    """Final confidence score with component breakdown and verification level."""
    final_score: float
    classifier_confidence: float
    extraction_quality: float
    location_score: float
    verification_level: str  # "low" | "medium" | "high"


class ConfidenceScorer:
    """Compute a composite confidence score (0-1) from classification,
    extraction, and geo-resolution outputs.

    Formula:
        final = 0.4 * classifier_confidence
              + 0.3 * extraction_quality
              + 0.3 * location_score

    Verification levels:
        high   → confidence > 0.85
        medium → 0.60 – 0.85
        low    → < 0.60
    """

    def __init__(
        self,
        classifier_weight: float = 0.4,
        extraction_weight: float = 0.3,
        location_weight: float = 0.3,
    ) -> None:
        total = classifier_weight + extraction_weight + location_weight
        self._w_c = classifier_weight / total
        self._w_e = extraction_weight / total
        self._w_l = location_weight / total

    @staticmethod
    def _verification_level(score: float) -> str:
        if score > 0.85:
            return "high"
        if score >= 0.60:
            return "medium"
        return "low"

    def score(
        self,
        classifier_confidence: float,
        extraction_quality: float,
        location_score: float = 0.0,
    ) -> ScoreResult:
        """Return the composite ``ScoreResult`` including verification level."""
        final = round(
            self._w_c * classifier_confidence
            + self._w_e * extraction_quality
            + self._w_l * location_score,
            4,
        )
        return ScoreResult(
            final_score=final,
            classifier_confidence=round(classifier_confidence, 4),
            extraction_quality=round(extraction_quality, 4),
            location_score=round(location_score, 4),
            verification_level=self._verification_level(final),
        )
