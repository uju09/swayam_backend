"""
Reddit ingestion client using PRAW.

Fetches recent posts from crisis-related subreddits, filtered by keywords.
"""

from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Any

import praw
from praw.models import Submission

from app.config import settings
from app.ingestion.keywords import is_relevant

logger = logging.getLogger(__name__)

# Subreddits to monitor
DEFAULT_SUBREDDITS: list[str] = [
    "worldnews",
    "war",
    "ukraine",
    "israelpalestine",
    "disaster",
    "news",
]


class RedditClient:
    """Fetch crisis-related posts from Reddit using PRAW."""

    def __init__(
        self,
        subreddits: list[str] | None = None,
        max_posts: int = 50,
    ) -> None:
        self._subreddits = subreddits or DEFAULT_SUBREDDITS
        self._max_posts = max_posts
        self._reddit: praw.Reddit | None = None

    def _connect(self) -> None:
        """Create the Reddit client (lazy)."""
        if self._reddit is not None:
            return

        if not settings.REDDIT_CLIENT_ID or not settings.REDDIT_CLIENT_SECRET:
            raise RuntimeError(
                "REDDIT_CLIENT_ID and REDDIT_CLIENT_SECRET must be set."
            )

        self._reddit = praw.Reddit(
            client_id=settings.REDDIT_CLIENT_ID,
            client_secret=settings.REDDIT_CLIENT_SECRET,
            user_agent=settings.REDDIT_USER_AGENT,
        )
        logger.info("Reddit client connected (read-only)")

    def fetch(self) -> list[dict[str, Any]]:
        """Fetch and filter recent posts from the configured subreddits.

        Returns a list of normalised post dicts:
        {
            "text": str,
            "source": "reddit",
            "timestamp": str (ISO 8601),
            "metadata": {
                "subreddit": str,
                "title": str,
                "selftext": str,
                "post_id": str,
            }
        }
        """
        self._connect()
        assert self._reddit is not None

        posts: list[dict[str, Any]] = []
        posts_per_sub = max(1, self._max_posts // len(self._subreddits))

        for sub_name in self._subreddits:
            try:
                subreddit = self._reddit.subreddit(sub_name)
                for submission in subreddit.new(limit=posts_per_sub):  # type: Submission
                    combined_text = f"{submission.title} {submission.selftext or ''}"

                    if not is_relevant(combined_text):
                        continue

                    ts = datetime.fromtimestamp(
                        submission.created_utc, tz=timezone.utc
                    ).isoformat()

                    posts.append({
                        "text": combined_text.strip(),
                        "source": "reddit",
                        "timestamp": ts,
                        "metadata": {
                            "subreddit": sub_name,
                            "title": submission.title,
                            "selftext": submission.selftext or "",
                            "post_id": submission.id,
                        },
                    })

                    if len(posts) >= self._max_posts:
                        break

            except Exception as exc:
                logger.error("Error fetching from r/%s: %s", sub_name, exc)

            if len(posts) >= self._max_posts:
                break

        logger.info("Reddit: fetched %d relevant posts", len(posts))
        return posts
