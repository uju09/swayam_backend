"""
Backward-compatibility shim — existing pipeline/ingestion code imports from
``app.config`` instead of ``app.core.config``.
"""

from app.core.config import settings, Settings  # noqa: F401
