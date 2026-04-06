"""
Application configuration loaded from environment variables.

Centralises all settings for the crisis intelligence pipeline,
including database, AI/ML models, social-media APIs, and alerting.
"""

from pydantic_settings import BaseSettings
from pydantic import Field


class Settings(BaseSettings):
    """Central configuration for the crisis intelligence pipeline."""

    # ── PostgreSQL / NeonDB ───────────────────────────────────
    DATABASE_URL: str = Field(
        default="",
        description="Async SQLAlchemy database URL (asyncpg driver). Set in .env",
    )

    # ── HuggingFace Inference API ────────────────────────────
    HF_API_KEY: str = Field(default="", description="HuggingFace Inference API key. Set in .env")

    # ── Model Names ──────────────────────────────────────────
    CLASSIFIER_MODEL: str = Field(
        default="meta-llama/Llama-3.1-8B-Instruct",
        description="HuggingFace model for disaster classification",
    )
    EXTRACTOR_MODEL: str = Field(
        default="meta-llama/Llama-3.1-8B-Instruct",
        description="HuggingFace model for structured extraction",
    )
    EMBEDDING_MODEL: str = Field(
        default="sentence-transformers/all-MiniLM-L6-v2",
        description="Sentence-transformer model for embeddings",
    )
    CHATBOT_MODEL: str = Field(
        default="meta-llama/Llama-3.1-8B-Instruct",
        description="HuggingFace model used in the RAG chatbot",
    )

    # ── Pipeline Tuning ──────────────────────────────────────
    CLASSIFIER_THRESHOLD: float = Field(
        default=0.5,
        description="Minimum confidence to consider a post disaster-relevant",
    )
    SEARCH_TOP_K: int = Field(default=5, description="Number of results for vector search")
    EMBEDDING_DIMENSION: int = Field(default=384, description="Dimension of embedding vectors")

    # ── Alert Filtering ──────────────────────────────────────
    ALERT_CONFIDENCE_THRESHOLD: float = Field(
        default=0.75,
        description="Minimum confidence to trigger an alert",
    )
    STORE_MIN_CONFIDENCE: float = Field(
        default=0.75,
        description="Minimum confidence to store an event",
    )

    # ── SMTP ─────────────────────────────────────────────────
    SMTP_HOST: str = Field(default="smtp.gmail.com", description="SMTP server host")
    SMTP_PORT: int = Field(default=587, description="SMTP server port")
    SMTP_USER: str = Field(default="", description="SMTP username. Set in .env")
    SMTP_PASSWORD: str = Field(default="", description="SMTP password. Set in .env")
    ALERT_FROM_EMAIL: str = Field(
        default="alerts@crisis-intel.io",
        description="Sender email for alert notifications",
    )

    # ── Reddit API ───────────────────────────────────────────
    REDDIT_CLIENT_ID: str = Field(default="", description="Reddit OAuth app client ID. Set in .env")
    REDDIT_CLIENT_SECRET: str = Field(default="", description="Reddit OAuth app client secret. Set in .env")
    REDDIT_USER_AGENT: str = Field(
        default="CrisisIntelligencePipeline/1.0",
        description="User-Agent string for Reddit API",
    )

    # ── Twitter / X API ──────────────────────────────────────
    TWITTER_BEARER_TOKEN: str = Field(default="", description="X / Twitter API v2 bearer token. Set in .env")

    model_config = {"env_file": ".env", "env_file_encoding": "utf-8", "extra": "ignore"}


settings = Settings()
