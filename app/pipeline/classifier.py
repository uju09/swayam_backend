"""
Disaster-relevance classifier using HuggingFace InferenceClient Chat API.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass

from app.config import settings
from app.utils.hf_client import get_hf_client

logger = logging.getLogger(__name__)


@dataclass
class ClassificationResult:
    """Result of disaster-relevance classification."""
    is_relevant: bool
    confidence: float


_CLASSIFIER_PROMPT = """You are a highly accurate disaster and crisis classifier.
Determine if the following text is relevant to a war, disaster, crisis, or emergency situation.
Return ONLY "YES" or "NO".

Text: "{text}"
Decision:"""


class DisasterClassifier:
    """Classifies text for disaster relevance via the HF Inference API."""

    def __init__(self, model_name: str | None = None) -> None:
        self._model_name = model_name or settings.CLASSIFIER_MODEL

    def classify(self, text: str) -> ClassificationResult:
        """Classify *text* and return a ``ClassificationResult``."""
        try:
            client = get_hf_client()
            prompt = _CLASSIFIER_PROMPT.format(text=text[:512])

            response = client.chat.completions.create(
                model=self._model_name,
                messages=[{"role": "user", "content": prompt}],
                max_tokens=5,
                temperature=0.1,
            )

            answer = response.choices[0].message.content.strip().upper()
            
            # Simulated confidence based on strict YES match
            is_relevant = "YES" in answer
            confidence = 0.95 if is_relevant else 0.05

            return ClassificationResult(is_relevant=is_relevant, confidence=confidence)

        except Exception as exc:
            logger.error("Classification failed: %s", exc)
            return ClassificationResult(is_relevant=False, confidence=0.0)
