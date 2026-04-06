"""
RAG-powered chatbot service for crisis intelligence.
Uses HuggingFace InferenceClient Chat API.
"""

from __future__ import annotations

import logging
from typing import Any

from app.config import settings
from app.services.embedding_service import EmbeddingService
from app.db.vector_store import VectorStore
from app.utils.hf_client import get_hf_client

logger = logging.getLogger(__name__)

_RAG_SYSTEM_PROMPT = (
    "You are a disaster response assistant. "
    "Use ONLY the provided crisis data to answer the user's question. "
    "Prioritize high urgency events in your response. "
    "Group similar incidents together when possible and provide a concise, "
    "actionable summary. "
    "Do NOT hallucinate or invent information. "
    "If the provided data is insufficient to answer the question, say so clearly."
)


class ChatbotService:
    """Retrieve relevant crisis events and generate a grounded response (RAG)."""

    def __init__(self) -> None:
        self.embedder = EmbeddingService()
        self.vector_store = VectorStore()

    def chat(self, user_query: str) -> dict[str, Any]:
        """Answer *user_query* grounded in the top-k crisis events."""
        query_embedding = self.embedder.get_embedding(user_query)
        try:
            events = self.vector_store.search_similar(
                query_embedding=query_embedding,
                top_k=settings.SEARCH_TOP_K,
            )
        except Exception as exc:
            logger.warning("Vector search failed (DB not initialized?): %s", exc)
            events = []

        if not events:
            return {
                "answer": "No crisis data is currently available to answer your question.",
                "sources": [],
                "query": user_query,
            }

        urgency_order = {"high": 0, "medium": 1, "low": 2}
        sorted_events = sorted(
            events,
            key=lambda e: urgency_order.get(e.get("urgency", "low"), 3),
        )

        context_parts: list[str] = []
        for i, evt in enumerate(sorted_events, 1):
            context_parts.append(
                f"Event {i} [Urgency: {evt.get('urgency', 'unknown').upper()}]: "
                f"{evt.get('text', 'N/A')} | Location: {evt.get('location', 'unknown')} | "
                f"Need: {evt.get('need', 'unknown')} | Confidence: {evt.get('confidence', 0):.2f}"
            )
        context_block = "\n".join(context_parts)

        sys_msg = {"role": "system", "content": f"{_RAG_SYSTEM_PROMPT}\n\n--- Crisis Data ---\n{context_block}\n---"}
        user_msg = {"role": "user", "content": user_query}

        try:
            client = get_hf_client()
            response = client.chat.completions.create(
                model=settings.CHATBOT_MODEL,
                messages=[sys_msg, user_msg],
                max_tokens=512,
                temperature=0.7,
            )
            answer = response.choices[0].message.content.strip()

        except Exception as exc:
            logger.error("Chat generation failed: %s", exc)
            answer = "Sorry, I was unable to generate a response at this time."

        return {
            "answer": answer,
            "sources": sorted_events,
            "query": user_query,
        }
