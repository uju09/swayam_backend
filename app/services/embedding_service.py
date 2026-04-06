"""
Embedding service using sentence-transformers.
"""

from __future__ import annotations

import logging

from sentence_transformers import SentenceTransformer

from app.config import settings

logger = logging.getLogger(__name__)


class EmbeddingService:
    """Generate dense vector embeddings for text."""

    def __init__(self, model_name: str | None = None) -> None:
        self._model_name = model_name or settings.EMBEDDING_MODEL
        self._model: SentenceTransformer | None = None

    def _load(self) -> None:
        if self._model is None:
            logger.info("Loading embedding model: %s", self._model_name)
            self._model = SentenceTransformer(self._model_name)

    def get_embedding(self, text: str) -> list[float]:
        """Return the embedding vector for *text*."""
        self._load()
        assert self._model is not None
        vector = self._model.encode(text, convert_to_numpy=True)
        return vector.tolist()

    def get_embeddings(self, texts: list[str]) -> list[list[float]]:
        """Return embedding vectors for a batch of texts."""
        self._load()
        assert self._model is not None
        vectors = self._model.encode(texts, convert_to_numpy=True)
        return [v.tolist() for v in vectors]
