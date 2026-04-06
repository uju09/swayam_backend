"""
Twitter / X ingestion client using Tweepy.

Fetches recent tweets matching crisis keywords.
Falls back to a mock client when the bearer token is not configured.
"""

from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Any

from app.config import settings
from app.ingestion.keywords import CRISIS_KEYWORDS, is_relevant

logger = logging.getLogger(__name__)

# Search queries sent to the Twitter v2 recent-search endpoint
DEFAULT_SEARCH_QUERIES: list[str] = [
    "need help",
    "trapped",
    "urgent help",
    "no food",
    "injured",
    "war zone",
]


class TwitterClient:
    """Fetch crisis-related tweets from X using Tweepy v2.

    If ``TWITTER_BEARER_TOKEN`` is not set the client operates in **mock mode**
    and returns an empty list with a warning — this lets the rest of the
    pipeline run without a Twitter API key during development.
    """

    def __init__(self, max_posts: int = 50) -> None:
        self._max_posts = max_posts
        self._client: Any = None
        self._mock = False

    def _connect(self) -> None:
        if self._client is not None or self._mock:
            return

        token = settings.TWITTER_BEARER_TOKEN
        if not token:
            logger.warning(
                "TWITTER_BEARER_TOKEN not set — TwitterClient running in MOCK mode"
            )
            self._mock = True
            return

        try:
            import tweepy

            self._client = tweepy.Client(
                bearer_token=token,
                wait_on_rate_limit=True,
            )
            logger.info("Twitter client connected")
        except Exception as exc:
            logger.error("Failed to create Twitter client: %s", exc)
            self._mock = True

    def fetch(self) -> list[dict[str, Any]]:
        """Fetch and filter recent tweets matching crisis queries.

        Returns a list of normalised post dicts:
        {
            "text": str,
            "source": "twitter",
            "timestamp": str (ISO 8601),
            "metadata": {
                "username": str | None,
                "tweet_id": str,
                "query": str,
            }
        }
        """
        self._connect()

        if self._mock:
            logger.info("Twitter mock mode — returning empty list")
            return []

        posts: list[dict[str, Any]] = []
        per_query = max(10, self._max_posts // len(DEFAULT_SEARCH_QUERIES))

        for query in DEFAULT_SEARCH_QUERIES:
            try:
                response = self._client.search_recent_tweets(
                    query=f"{query} -is:retweet lang:en",
                    max_results=min(per_query, 100),  # API max 100
                    tweet_fields=["created_at", "author_id", "text"],
                    user_fields=["username"],
                    expansions=["author_id"],
                )

                if not response or not response.data:
                    continue

                # Build author lookup
                users_lookup: dict[str, str] = {}
                if response.includes and "users" in response.includes:
                    for u in response.includes["users"]:
                        users_lookup[u.id] = u.username

                for tweet in response.data:
                    if not is_relevant(tweet.text):
                        continue

                    ts = (
                        tweet.created_at.isoformat()
                        if tweet.created_at
                        else datetime.now(tz=timezone.utc).isoformat()
                    )

                    posts.append({
                        "text": tweet.text,
                        "source": "twitter",
                        "timestamp": ts,
                        "metadata": {
                            "username": users_lookup.get(tweet.author_id),
                            "tweet_id": str(tweet.id),
                            "query": query,
                        },
                    })

                    if len(posts) >= self._max_posts:
                        break

            except Exception as exc:
                logger.error("Error searching Twitter for '%s': %s", query, exc)

            if len(posts) >= self._max_posts:
                break

        logger.info("Twitter: fetched %d relevant tweets", len(posts))
        return posts
