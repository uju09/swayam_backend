"""
Centralised crisis-related keyword list and relevance filter.
"""

from __future__ import annotations

import re

# ── Keyword lists ─────────────────────────────────────────────

CRISIS_KEYWORDS: list[str] = [
    # Aid / distress signals
    "help",
    "urgent",
    "stuck",
    "trapped",
    "need food",
    "no water",
    "injured",
    "need help",
    "urgent help",
    "no food",
    "war zone",
    "under attack",
    "bombing",
    "shelling",
    "casualties",
    "evacuation",
    "displaced",
    "refugees",
    "humanitarian",
    "emergency",
    "rescue",
    "medical aid",
    "shelter",
    "crisis",
    "disaster",
    "earthquake",
    "flood",
    "famine",
    "airstrike",
    "ceasefire",
    "blockade",
    "siege",
]

# Pre-compile a single regex pattern for fast matching
_KEYWORD_PATTERN: re.Pattern[str] = re.compile(
    "|".join(re.escape(kw) for kw in CRISIS_KEYWORDS),
    re.IGNORECASE,
)


def is_relevant(text: str) -> bool:
    """Return True if *text* contains at least one crisis keyword."""
    return bool(_KEYWORD_PATTERN.search(text))


def matched_keywords(text: str) -> list[str]:
    """Return all crisis keywords found in *text* (deduplicated, lowered)."""
    return list({m.group().lower() for m in _KEYWORD_PATTERN.finditer(text)})
