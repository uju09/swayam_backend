import pytest
import asyncio
import httpx
from unittest.mock import AsyncMock, patch, MagicMock
from app.ingestion.reddit_scraper import RedditScraper

# Helper to create fake reddit data structure
def make_reddit_data(posts_data):
    children = [{"data": pd} for pd in posts_data]
    return {"data": {"children": children}}

@pytest.mark.parametrize("keyword", [
    "help", "urgent", "stuck", "trapped", "need food",
    "no water", "injured", "earthquake", "flood", "airstrike"
])
def test_fetch_various_keywords(keyword):
    """Test 10 different relevant keywords (10 tests)."""
    scraper = RedditScraper(subreddits=["test"], max_posts=10)
    fake_data = make_reddit_data([{
        "title": f"Someone is {keyword} here",
        "selftext": "Please assist",
        "author": "user1",
        "id": "p1"
    }])
    
    with patch("httpx.AsyncClient") as mock_client_class:
        mock_client = AsyncMock()
        mock_client_class.return_value.__aenter__.return_value = mock_client
        mock_response = MagicMock()
        mock_response.json.return_value = fake_data
        mock_client.get = AsyncMock(return_value=mock_response)
        
        posts = asyncio.run(scraper.fetch())
        assert len(posts) == 1
        assert "user1" in posts[0]["username"]

@pytest.mark.parametrize("keyword", [
    "gaming", "cooking", "movies", "sports", "python",
    "music", "vacation", "comedy", "funny", "puppies"
])
def test_fetch_irrelevant_keywords(keyword):
    """Test 10 different irrelevant keywords (10 tests)."""
    scraper = RedditScraper(subreddits=["test"], max_posts=10)
    fake_data = make_reddit_data([{
        "title": f"Look at this {keyword}",
        "selftext": "It is amazing",
        "author": "user1",
        "id": "p1"
    }])
    
    with patch("httpx.AsyncClient") as mock_client_class:
        mock_client = AsyncMock()
        mock_client_class.return_value.__aenter__.return_value = mock_client
        mock_response = MagicMock()
        mock_response.json.return_value = fake_data
        mock_client.get = AsyncMock(return_value=mock_response)
        
        posts = asyncio.run(scraper.fetch())
        assert len(posts) == 0

@pytest.mark.parametrize("missing_field", [
    "title", "selftext", "author", "id", "created_utc",
    "permalink", "data", "children", "completely_empty", "null_data"
])
def test_fetch_malformed_json(missing_field):
    """Test 10 malformed JSON structures (10 tests)."""
    scraper = RedditScraper(subreddits=["test"], max_posts=10)
    
    valid_post = {
        "title": "earthquake",
        "selftext": "details",
        "author": "user1",
        "id": "p1",
        "created_utc": 1000000,
        "permalink": "/r/test"
    }
    
    if missing_field == "completely_empty":
        fake_data = {}
    elif missing_field == "null_data":
        fake_data = {"data": None}
    elif missing_field == "children":
        fake_data = {"data": {}}
    elif missing_field == "data":
        fake_data = make_reddit_data([{}])  # Post data is empty dict
        fake_data["data"]["children"][0] = {} # missing "data" key in child
    else:
        del valid_post[missing_field]
        if missing_field not in ["title", "selftext"]:
            valid_post["title"] = "earthquake"
        fake_data = make_reddit_data([valid_post])

    with patch("httpx.AsyncClient") as mock_client_class:
        mock_client = AsyncMock()
        mock_client_class.return_value.__aenter__.return_value = mock_client
        mock_response = MagicMock()
        mock_response.json.return_value = fake_data
        mock_client.get = AsyncMock(return_value=mock_response)
        
        posts = asyncio.run(scraper.fetch())
        
        if missing_field in ["completely_empty", "null_data", "children", "data"]:
            assert len(posts) == 0
        else:
            if missing_field == "title":
                assert len(posts) == 0
            else:
                assert len(posts) == 1

@pytest.mark.parametrize("error_type", [
    httpx.ConnectError("connect"),
    httpx.ReadTimeout("timeout"),
    httpx.HTTPStatusError("403", request=MagicMock(), response=MagicMock()),
    httpx.HTTPStatusError("404", request=MagicMock(), response=MagicMock()),
    httpx.HTTPStatusError("429", request=MagicMock(), response=MagicMock()),
    httpx.HTTPStatusError("500", request=MagicMock(), response=MagicMock()),
    httpx.HTTPStatusError("502", request=MagicMock(), response=MagicMock()),
    httpx.HTTPStatusError("503", request=MagicMock(), response=MagicMock()),
    Exception("random generic error"),
    ValueError("JSON decode error")
])
def test_fetch_http_errors(error_type):
    """Test 10 HTTP and network errors (10 tests)."""
    scraper = RedditScraper(subreddits=["test"], max_posts=10)
    
    with patch("httpx.AsyncClient") as mock_client_class:
        mock_client = AsyncMock()
        mock_client_class.return_value.__aenter__.return_value = mock_client
        
        if isinstance(error_type, httpx.HTTPStatusError):
            mock_response = MagicMock()
            mock_response.raise_for_status.side_effect = error_type
            mock_client.get = AsyncMock(return_value=mock_response)
        elif isinstance(error_type, ValueError):
            mock_response = MagicMock()
            mock_response.raise_for_status.return_value = None
            mock_response.json.side_effect = error_type
            mock_client.get = AsyncMock(return_value=mock_response)
        else:
            mock_client.get.side_effect = error_type
            
        posts = asyncio.run(scraper.fetch())
        assert len(posts) == 0

@pytest.mark.parametrize("max_posts, expected_posts", [
    (1, 1),
    (2, 2),
    (3, 3),
    (5, 5),
    (10, 10)
])
def test_fetch_max_posts_limits(max_posts, expected_posts):
    """Test 5 different max_posts limits (5 tests)."""
    scraper = RedditScraper(subreddits=["test"], max_posts=max_posts)
    
    posts_data = [{"title": f"earthquake {i}", "id": f"p{i}"} for i in range(20)]
    fake_data = make_reddit_data(posts_data)
    
    with patch("httpx.AsyncClient") as mock_client_class:
        mock_client = AsyncMock()
        mock_client_class.return_value.__aenter__.return_value = mock_client
        mock_response = MagicMock()
        mock_response.json.return_value = fake_data
        mock_client.get = AsyncMock(return_value=mock_response)
        
        posts = asyncio.run(scraper.fetch())
        assert len(posts) == expected_posts

@pytest.mark.parametrize("sub_count, max_posts", [
    (1, 10),
    (2, 10),
    (3, 10),
    (4, 20),
    (5, 25)
])
def test_fetch_multiple_subreddits(sub_count, max_posts):
    """Test fetching across 5 multiple subreddits configurations (5 tests)."""
    subs = [f"sub{i}" for i in range(sub_count)]
    scraper = RedditScraper(subreddits=subs, max_posts=max_posts)
    
    fake_data = make_reddit_data([{"title": "earthquake", "id": "p"} for _ in range(10)])
    
    with patch("httpx.AsyncClient") as mock_client_class:
        mock_client = AsyncMock()
        mock_client_class.return_value.__aenter__.return_value = mock_client
        mock_response = MagicMock()
        mock_response.json.return_value = fake_data
        mock_client.get = AsyncMock(return_value=mock_response)
        
        posts = asyncio.run(scraper.fetch())
        
        # The mock always returns 10 posts per subreddit request.
        # The scraper collects them until it hits max_posts.
        expected = min(max_posts, 10 * sub_count)
            
        assert len(posts) == expected
