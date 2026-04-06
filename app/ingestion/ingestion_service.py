"""
Ingestion service — fetches posts from Reddit + Twitter, normalises them,
and sends each through the crisis pipeline.
"""

from __future__ import annotations

import logging
from typing import Any

from app.ingestion.reddit_client import RedditClient
from app.ingestion.twitter_client import TwitterClient
from app.pipeline.pipeline import CrisisPipeline

logger = logging.getLogger(__name__)


class IngestionService:
    """Orchestrate data ingestion from multiple social-media sources and
    feed results into the crisis intelligence pipeline."""

    def __init__(self, max_posts_per_source: int = 50) -> None:
        self.reddit = RedditClient(max_posts=max_posts_per_source)
        self.twitter = TwitterClient(max_posts=max_posts_per_source)
        self.pipeline = CrisisPipeline()

    def run(self) -> dict[str, Any]:
        """Execute a single ingestion pass.

        1. Fetch posts from Reddit and Twitter
        2. Process each through the crisis pipeline
        3. Return a summary of results

        Returns:
            {
                "processed": int,
                "stored": int,
                "skipped": int,
                "errors": int,
                "sources": {"reddit": int, "twitter": int},
            }
        """
        # ── 1. Fetch from all sources ─────────────────────────
        all_posts: list[dict[str, Any]] = []

        try:
            reddit_posts = self.reddit.fetch()
            all_posts.extend(reddit_posts)
            logger.info("Fetched %d posts from Reddit", len(reddit_posts))
        except Exception as exc:
            logger.error("Reddit ingestion failed: %s", exc)
            reddit_posts = []

        try:
            twitter_posts = self.twitter.fetch()
            all_posts.extend(twitter_posts)
            logger.info("Fetched %d posts from Twitter", len(twitter_posts))
        except Exception as exc:
            logger.error("Twitter ingestion failed: %s", exc)
            twitter_posts = []

        logger.info("Total posts to process: %d", len(all_posts))

        # ── 2. Process each post ──────────────────────────────
        processed = 0
        stored = 0
        skipped = 0
        errors = 0

        for post in all_posts:
            text = post.get("text", "")
            if not text.strip():
                skipped += 1
                continue

            try:
                result = self.pipeline.process(raw_text=text)
                processed += 1

                if result.get("stored", False):
                    stored += 1
                else:
                    skipped += 1

            except Exception as exc:
                logger.error(
                    "Pipeline error for %s post: %s",
                    post.get("source", "unknown"),
                    exc,
                )
                errors += 1

        # ── 3. Summary ────────────────────────────────────────
        summary = {
            "processed": processed,
            "stored": stored,
            "skipped": skipped,
            "errors": errors,
            "sources": {
                "reddit": len(reddit_posts),
                "twitter": len(twitter_posts),
            },
        }
        logger.info("Ingestion complete: %s", summary)
        return summary
