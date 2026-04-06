"""
Non-API Reddit scraper using httpx.

Fetches recent posts from crisis-related subreddits via the `.json` endpoint,
avoiding the need for PRAW or Reddit API credentials.
"""

from __future__ import annotations

import logging
import urllib.parse
from datetime import datetime, timezone
import httpx
from typing import Any

from app.ingestion.keywords import is_relevant

logger = logging.getLogger(__name__)

DEFAULT_SUBREDDITS: list[str] = [
    "worldnews",
    "war",
    "ukraine",
    "israelpalestine",
    "disaster",
    "news",
]

class RedditScraper:
    """Fetch crisis-related posts from Reddit without API keys."""

    def __init__(
        self,
        subreddits: list[str] | None = None,
        keywords: list[str] | None = None,
        max_posts: int = 50,
    ) -> None:
        self._subreddits = subreddits or DEFAULT_SUBREDDITS
        self._keywords = keywords
        self._max_posts = max_posts
        # Custom user agent to prevent instant blocking
        self._headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
        }

    async def fetch(self) -> list[dict[str, Any]]:
        """Fetch and filter recent posts from the configured subreddits.

        Returns a list of normalised post dicts matching the IngestRequest schema:
        {
            "source": "Reddit",
            "username": str,
            "external_post_id": str,
            "text": str,
            "url": str,
            "created_at": str (ISO 8601),
        }
        """
        posts: list[dict[str, Any]] = []
        if self._keywords:
            items_to_fetch = self._keywords
            url_template = "https://www.reddit.com/search.json?q={encoded_item}&sort=new&limit={limit}"
            logger.info("Scraping Reddit Search natively for %d keywords.", len(self._keywords))
        else:
            items_to_fetch = self._subreddits
            url_template = "https://www.reddit.com/r/{item}/new.json?limit={limit}"
            
        posts_per_item = max(1, self._max_posts // len(items_to_fetch))

        async with httpx.AsyncClient(headers=self._headers, timeout=10.0) as client:
            for item in items_to_fetch:
                encoded = urllib.parse.quote(item)
                url = url_template.format(item=item, encoded_item=encoded, limit=posts_per_item)
                try:
                    response = await client.get(url)
                    response.raise_for_status()
                    data = response.json()
                    
                    children = data.get("data", {}).get("children", [])
                    for child in children:
                        post_data = child.get("data", {})
                        
                        title = post_data.get("title", "")
                        selftext = post_data.get("selftext", "")
                        combined_text = f"{title}\n{selftext}".strip()
                        
                        if not is_relevant(combined_text):
                            continue
                            
                        # Use integer timestamp directly
                        created_utc = post_data.get("created_utc")
                        if created_utc:
                            ts = datetime.fromtimestamp(created_utc, tz=timezone.utc).isoformat()
                        else:
                            ts = datetime.now(timezone.utc).isoformat()
                            
                        permalink = post_data.get("permalink", "")
                        
                        posts.append({
                            "source": "Reddit",
                            "username": post_data.get("author", "unknown"),
                            "external_post_id": post_data.get("id", ""),
                            "text": combined_text,
                            "url": f"https://www.reddit.com{permalink}" if permalink else "",
                            "created_at": ts,
                        })

                        if len(posts) >= self._max_posts:
                            break

                except Exception as exc:
                    logger.error("Error fetching targeting %s: %s", item, exc)

                if len(posts) >= self._max_posts:
                    break

        logger.info("Reddit Scraper: fetched %d relevant posts", len(posts))
        return posts
