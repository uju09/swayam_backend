"""
Shared Hugging Face Inference API client.
Uses the official huggingface_hub InferenceClient.
"""

import logging
from typing import Optional

from huggingface_hub import InferenceClient

from app.config import settings

logger = logging.getLogger(__name__)

_client: Optional[InferenceClient] = None


def get_hf_client() -> InferenceClient:
    """Return a singleton InferenceClient."""
    global _client
    if _client is None:
        if not settings.HF_API_KEY:
            raise RuntimeError("HF_API_KEY must be set in the environment / .env file.")
        
        # We set a generous timeout since free models might take time to load
        _client = InferenceClient(
            api_key=settings.HF_API_KEY,
            timeout=60,
        )
    return _client
