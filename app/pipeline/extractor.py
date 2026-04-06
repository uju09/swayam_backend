"""
Structured crisis-data extractor using the HuggingFace InferenceClient Chat API.
"""

from __future__ import annotations

import json
import logging
import re
from dataclasses import dataclass
from typing import Optional

from app.config import settings
from app.utils.hf_client import get_hf_client

logger = logging.getLogger(__name__)

MAX_RETRIES = 3


@dataclass
class ExtractionResult:
    """Structured information extracted from a crisis post."""
    is_relevant: bool = False
    is_aid_request: bool = False
    type: str = "other"             # "emergency" | "info" | "other"
    need: Optional[str] = None
    location: Optional[str] = None
    urgency: str = "low"            # "low" | "medium" | "high"
    people_count: Optional[int] = None
    additional_context: Optional[str] = None
    raw_output: str = ""
    success: bool = False
    quality_score: float = 0.0      # 0-1 measure of extraction quality


_EXTRACTION_PROMPT = """You are a crisis information extraction assistant.

Analyze the following social media post and extract structured information.

IMPORTANT RULES:
- Return ONLY a valid JSON object
- Do NOT hallucinate missing data
- Use null for any missing field
- "is_aid_request" must be true ONLY if the post explicitly requests help
- Do not include markdown blocks like ```json

Post: "{text}"

Target JSON structure:
{{
  "is_relevant": boolean,
  "is_aid_request": boolean,
  "type": "emergency" | "info" | "other",
  "need": string or null,
  "location": string or null,
  "urgency": "low" | "medium" | "high",
  "people_count": integer or null,
  "additional_context": string or null
}}

JSON:"""


class CrisisExtractor:
    """Uses the HuggingFace Inference API to extract structured crisis data."""

    VALID_TYPES = {"emergency", "info", "other"}
    VALID_URGENCIES = {"low", "medium", "high"}

    def __init__(self, model_name: str | None = None) -> None:
        self._model_name = model_name or settings.EXTRACTOR_MODEL

    @staticmethod
    def _extract_json(text: str) -> Optional[dict]:
        """Try multiple strategies to pull a JSON object from *text*."""
        try:
            return json.loads(text.strip())
        except json.JSONDecodeError:
            pass

        match = re.search(r"\{[^{}]*(?:\{[^{}]*\}[^{}]*)*\}", text, re.DOTALL)
        if match:
            try:
                return json.loads(match.group())
            except json.JSONDecodeError:
                pass

        return None

    def _validate(self, data: dict) -> dict:
        """Clamp values to allowed enumerations and enforce types."""
        data["is_relevant"] = bool(data.get("is_relevant", False))
        data["is_aid_request"] = bool(data.get("is_aid_request", False))
        data["type"] = data.get("type", "other") if data.get("type") in self.VALID_TYPES else "other"
        data["urgency"] = data.get("urgency", "low") if data.get("urgency") in self.VALID_URGENCIES else "low"
        data["location"] = data.get("location") or None
        data["need"] = data.get("need") or None
        data["additional_context"] = data.get("additional_context") or None

        pc = data.get("people_count")
        try:
            data["people_count"] = int(pc) if pc is not None else None
        except (ValueError, TypeError):
            data["people_count"] = None

        return data

    @staticmethod
    def _compute_quality(data: dict) -> float:
        """Score how 'complete' the extraction is (0-1)."""
        score = 0.0
        if data.get("type") in ("emergency", "info", "other"): score += 0.15
        if isinstance(data.get("is_relevant"), bool): score += 0.10
        if isinstance(data.get("is_aid_request"), bool): score += 0.10
        if data.get("location"): score += 0.20
        if data.get("need"): score += 0.20
        if data.get("urgency") in ("low", "medium", "high"): score += 0.10
        if data.get("people_count") is not None: score += 0.05
        if data.get("additional_context"): score += 0.10
        return round(score, 4)

    def _safe_default(self, raw_output: str = "") -> ExtractionResult:
        return ExtractionResult(
            raw_output=raw_output, success=False, quality_score=0.0
        )

    def extract(self, text: str) -> ExtractionResult:
        """Run extraction on *text* with up to 3 retries on parse failure."""
        prompt = _EXTRACTION_PROMPT.format(text=text[:512])
        last_raw = ""
        client = get_hf_client()

        for attempt in range(1, MAX_RETRIES + 1):
            try:
                response = client.chat.completions.create(
                    model=self._model_name,
                    messages=[{"role": "user", "content": prompt}],
                    max_tokens=300,
                    temperature=0.1,
                )

                generated = response.choices[0].message.content.strip()
                last_raw = generated

                parsed = self._extract_json(last_raw)
                if parsed is None:
                    logger.warning("Attempt %d: parse failed: %s", attempt, last_raw[:200])
                    continue

                validated = self._validate(parsed)
                quality = self._compute_quality(validated)

                return ExtractionResult(
                    is_relevant=validated["is_relevant"],
                    is_aid_request=validated["is_aid_request"],
                    type=validated["type"],
                    need=validated["need"],
                    location=validated["location"],
                    urgency=validated["urgency"],
                    people_count=validated["people_count"],
                    additional_context=validated["additional_context"],
                    raw_output=last_raw,
                    success=True,
                    quality_score=quality,
                )

            except Exception as exc:
                logger.error("Attempt %d extraction error: %s", attempt, exc)
                last_raw = str(exc)

        logger.error("All %d extraction attempts failed", MAX_RETRIES)
        return self._safe_default(raw_output=last_raw)
