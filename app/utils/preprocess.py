"""
Text preprocessing utilities for social-media content.

Enhanced:
- HTML entity decoding
- Emoji removal
- RT prefix removal
- Repeated punctuation collapsing
"""

import html
import re


class TextPreprocessor:
    """Clean and normalise raw social-media text before pipeline processing."""

    # Compiled patterns (class-level for reuse)
    _URL_RE = re.compile(r"https?://\S+|www\.\S+")
    _MENTION_RE = re.compile(r"@\w+")
    _HASHTAG_RE = re.compile(r"#")
    _WHITESPACE_RE = re.compile(r"\s+")
    _SPECIAL_CHARS_RE = re.compile(r"[^\w\s.,!?;:'\"-]")
    _RT_RE = re.compile(r"^RT\s+", re.IGNORECASE)
    _REPEATED_PUNCT_RE = re.compile(r"([!?.]){3,}")
    _EMOJI_RE = re.compile(
        "["
        "\U0001F600-\U0001F64F"  # emoticons
        "\U0001F300-\U0001F5FF"  # symbols & pictographs
        "\U0001F680-\U0001F6FF"  # transport & map
        "\U0001F1E0-\U0001F1FF"  # flags
        "\U00002702-\U000027B0"
        "\U000024C2-\U0001F251"
        "]+",
        flags=re.UNICODE,
    )

    @classmethod
    def clean(cls, text: str) -> str:
        """Return a cleaned version of *text*.

        Steps:
        1. Decode HTML entities (&amp; → &, etc.)
        2. Remove URLs
        3. Remove @mentions
        4. Strip '#' symbols (keep the word)
        5. Remove RT prefix
        6. Remove emojis
        7. Remove non-standard special characters
        8. Collapse repeated punctuation (!!!→!)
        9. Collapse whitespace
        10. Strip leading/trailing whitespace
        11. Lowercase
        """
        text = html.unescape(text)
        text = cls._URL_RE.sub("", text)
        text = cls._MENTION_RE.sub("", text)
        text = cls._HASHTAG_RE.sub("", text)
        text = cls._RT_RE.sub("", text)
        text = cls._EMOJI_RE.sub("", text)
        text = cls._SPECIAL_CHARS_RE.sub("", text)
        text = cls._REPEATED_PUNCT_RE.sub(r"\1", text)
        text = cls._WHITESPACE_RE.sub(" ", text)
        text = text.strip().lower()
        return text

    @classmethod
    def truncate(cls, text: str, max_length: int = 512) -> str:
        """Truncate *text* to *max_length* characters."""
        return text[:max_length]

    @classmethod
    def preprocess(cls, text: str, max_length: int = 512) -> str:
        """Full preprocessing: clean then truncate."""
        return cls.truncate(cls.clean(text), max_length)
