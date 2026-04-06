"""
Pipeline service — wraps the existing CrisisPipeline to produce the unified
result dict required by the ingestion flow.

Delegates to:
    - TextPreprocessor
    - DisasterClassifier
    - CrisisExtractor
    - GeoResolver
    - ConfidenceScorer
    - EmbeddingService
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Any, Optional

from app.pipeline.classifier import DisasterClassifier
from app.pipeline.extractor import CrisisExtractor
from app.pipeline.scorer import ConfidenceScorer
from app.services.embedding_service import EmbeddingService
from app.services.geo_service import GeoService
from app.utils.preprocess import TextPreprocessor

logger = logging.getLogger(__name__)


@dataclass
class PipelineOutput:
    """Structured output from the AI pipeline."""

    is_relevant: bool
    need: Optional[str]
    location: Optional[str]
    urgency: str
    people_count: Optional[int]
    is_aid_request: bool
    lat: Optional[float]
    lon: Optional[float]
    confidence: float
    categories: list[str]
    embedding: list[float]
    additional_context: Optional[str] = None


class PipelineService:
    """End-to-end AI pipeline that processes raw text into structured crisis data.

    Pipeline steps:
        1. Preprocess text
        2. Classify disaster relevance
        3. Extract structured fields
        4. Resolve location → lat/lon
        5. Compute confidence score
        6. Generate embedding
        7. Return structured result
    """

    def __init__(self) -> None:
        self.classifier = DisasterClassifier()
        self.extractor = CrisisExtractor()
        self.scorer = ConfidenceScorer()
        self.embedder = EmbeddingService()
        self.geo = GeoService()

    def process_text(self, text: str) -> dict[str, Any]:
        """Process raw text through the full AI pipeline.

        Returns a dict with all fields needed for DB insertion:
        {
            "is_relevant": bool,
            "need": str | None,
            "location": str | None,
            "urgency": str,
            "people_count": int | None,
            "is_aid_request": bool,
            "lat": float | None,
            "lon": float | None,
            "confidence": float,
            "categories": list[str],
            "embedding": list[float],
            "additional_context": str | None,
        }
        """
        # 1 — Preprocess
        cleaned = TextPreprocessor.preprocess(text)
        logger.info("Pipeline: cleaned text (%d chars)", len(cleaned))

        # 2 — Classify
        classification = self.classifier.classify(cleaned)
        logger.info("Pipeline: is_relevant=%s, clf_conf=%.4f",
                     classification.is_relevant, classification.confidence)

        # 3 — Extract structured fields
        extraction = self.extractor.extract(cleaned)
        logger.info("Pipeline: urgency=%s, aid_request=%s",
                     extraction.urgency, extraction.is_aid_request)

        # 4 — Geo-resolve
        geo_result = self.geo.resolve(extraction.location)
        lat = geo_result.get("lat")
        lon = geo_result.get("lon")

        # 5 — Confidence score
        from app.services.geo_resolver import GeoResolver
        location_score = GeoResolver.precision_to_score(
            geo_result.get("precision", "low")
        )
        score_result = self.scorer.score(
            classifier_confidence=classification.confidence,
            extraction_quality=extraction.quality_score,
            location_score=location_score,
        )
        logger.info("Pipeline: confidence=%.4f", score_result.final_score)

        # 6 — Embedding
        embed_text = (
            f"Need: {extraction.need or 'unknown'}, "
            f"Location: {extraction.location or 'unknown'}, "
            f"Urgency: {extraction.urgency}, "
            f"Context: {cleaned}"
        )
        embedding = self.embedder.get_embedding(embed_text)

        # 7 — Infer categories from extracted fields
        categories = self._infer_categories(extraction.need, extraction.type)

        return {
            "is_relevant": extraction.is_relevant,
            "need": extraction.need,
            "location": extraction.location,
            "urgency": extraction.urgency,
            "people_count": extraction.people_count,
            "is_aid_request": extraction.is_aid_request,
            "lat": lat,
            "lon": lon,
            "confidence": score_result.final_score,
            "categories": categories,
            "embedding": embedding,
            "additional_context": extraction.additional_context,
        }

    @staticmethod
    def _infer_categories(need: Optional[str], event_type: Optional[str]) -> list[str]:
        """Infer aid categories from extracted need and type fields."""
        known = {"food", "water", "medicine", "shelter", "clothing", "rescue", "other"}
        categories: list[str] = []

        if need:
            need_lower = need.lower()
            for k in known:
                if k in need_lower:
                    categories.append(k)

        if not categories:
            categories.append("other")

        return categories
