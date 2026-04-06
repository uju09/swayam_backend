"""
Pipeline orchestrator — ties classifier → extractor → geo → scorer → embedder → store.

Upgrades:
- Extended output schema with geo, is_aid_request, people_count
- Alert filtering: only stores events meeting strict criteria
- Improved embedding input format
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, asdict
from typing import Any, Optional

from app.pipeline.classifier import DisasterClassifier, ClassificationResult
from app.pipeline.extractor import CrisisExtractor, ExtractionResult
from app.pipeline.scorer import ConfidenceScorer, ScoreResult
from app.services.embedding_service import EmbeddingService
from app.services.geo_resolver import GeoResolver, GeoResult
from app.db.vector_store import VectorStore
from app.utils.preprocess import TextPreprocessor

logger = logging.getLogger(__name__)


@dataclass
class PipelineResult:
    """Full output of the crisis pipeline (extended schema)."""
    original_text: str
    classification: dict[str, Any]
    extraction: dict[str, Any]
    geo: dict[str, Any]
    scoring: dict[str, Any]
    stored: bool = False


class CrisisPipeline:
    """End-to-end crisis intelligence pipeline.

    Alert-filtering rules (for storage):
    - is_relevant == True
    - is_aid_request == True
    - urgency == "high"
    - confidence > 0.75

    Events that do not pass the filter are still processed and returned
    to the caller—they are simply not persisted to the database.
    """

    STORE_MIN_CONFIDENCE = 0.75

    def __init__(self) -> None:
        self.classifier = DisasterClassifier()
        self.extractor = CrisisExtractor()
        self.scorer = ConfidenceScorer()
        self.embedder = EmbeddingService()
        self.geo_resolver = GeoResolver()
        self.vector_store = VectorStore()

    # ── Alert filter ──────────────────────────────────────────
    @staticmethod
    def _should_store(
        extraction: ExtractionResult,
        confidence: float,
    ) -> bool:
        """Return True only if the event meets all alert-filtering criteria."""
        return (
            extraction.is_relevant
            and extraction.is_aid_request
            and extraction.urgency == "high"
            and confidence > CrisisPipeline.STORE_MIN_CONFIDENCE
        )

    # ── Main pipeline ─────────────────────────────────────────
    def process(self, raw_text: str, force_store: bool = False) -> dict[str, Any]:
        """Run the full pipeline on *raw_text*.

        1. Preprocess
        2. Classify
        3. Extract structured data
        4. Geo-resolve location
        5. Score confidence
        6. Generate embedding
        7. Store if alert criteria met (or force_store=True)

        Returns a JSON-serialisable dict matching the extended schema.
        """
        # 1 — Preprocess
        cleaned = TextPreprocessor.preprocess(raw_text)
        logger.info("Cleaned text: %s", cleaned[:100])

        # 2 — Classify
        classification: ClassificationResult = self.classifier.classify(cleaned)
        logger.info(
            "Classification: relevant=%s, conf=%.4f",
            classification.is_relevant,
            classification.confidence,
        )

        # 3 — Extract
        extraction: ExtractionResult = self.extractor.extract(cleaned)
        logger.info(
            "Extraction: aid=%s, type=%s, quality=%.2f",
            extraction.is_aid_request,
            extraction.type,
            extraction.quality_score,
        )

        # 4 — Geo-resolve
        geo: GeoResult = self.geo_resolver.resolve(extraction.location)
        location_score = GeoResolver.precision_to_score(geo.location_precision)
        logger.info(
            "Geo: precision=%s, coords=%s",
            geo.location_precision,
            geo.coordinates,
        )

        # 5 — Score
        score_result: ScoreResult = self.scorer.score(
            classifier_confidence=classification.confidence,
            extraction_quality=extraction.quality_score,
            location_score=location_score,
        )
        logger.info(
            "Scoring: confidence=%.4f, verification=%s",
            score_result.final_score,
            score_result.verification_level,
        )

        # 6 — Embed (structured format for richer vectors)
        embed_text = (
            f"Need: {extraction.need or 'unknown'}, "
            f"Location: {extraction.location or 'unknown'}, "
            f"Urgency: {extraction.urgency}, "
            f"Context: {cleaned}"
        )
        embedding = self.embedder.get_embedding(embed_text)

        # 7 — Conditional storage (alert filtering)
        stored = False
        should_store = force_store or self._should_store(extraction, score_result.final_score)
        if should_store:
            try:
                self.vector_store.insert_event(
                    text=raw_text,
                    location=extraction.location,
                    need=extraction.need,
                    urgency=extraction.urgency,
                    event_type=extraction.type,
                    confidence=score_result.final_score,
                    embedding=embedding,
                    is_aid_request=extraction.is_aid_request,
                    people_count=extraction.people_count,
                    additional_context=extraction.additional_context,
                    coordinates=geo.coordinates,
                )
                stored = True
            except Exception as exc:
                logger.warning("Storage skipped: %s", exc)
        else:
            logger.info("Event did not pass alert filter — not stored.")

        # ── Build response ────────────────────────────────────
        result = PipelineResult(
            original_text=raw_text,
            classification={
                "is_relevant": extraction.is_relevant,
                "is_aid_request": extraction.is_aid_request,
                "type": extraction.type,
            },
            extraction={
                "need": extraction.need,
                "location": extraction.location,
                "people_count": extraction.people_count,
                "urgency": extraction.urgency,
                "additional_context": extraction.additional_context,
            },
            geo={
                "coordinates": geo.coordinates,
                "location_precision": geo.location_precision,
            },
            scoring={
                "confidence": score_result.final_score,
                "verification_level": score_result.verification_level,
            },
            stored=stored,
        )
        return asdict(result)
