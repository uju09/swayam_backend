#!/usr/bin/env python3
"""
End-to-end integration test:
  1. Scrape crisis-related posts from multiple subreddits
  2. Run each through the full AI pipeline (classify → extract → geo → score → embed)
  3. Store raw posts + crisis events in the PostgreSQL database
  4. Print detailed results

Usage:
    python test_pipeline_e2e.py
"""

from __future__ import annotations

import asyncio
import json
import logging
import sys
import time
from datetime import datetime, timezone
from typing import Any

# ── Logging setup ─────────────────────────────────────────────
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s  %(levelname)-8s  %(name)s  %(message)s",
)
logger = logging.getLogger("e2e_test")

# ── Imports from the app ──────────────────────────────────────
from app.core.database import init_db, async_session_factory
from app.ingestion.reddit_scraper import RedditScraper
from app.services.pipeline_service import PipelineService
from app.repositories import crud
from app.services.alert_service import AlertService

# Force model loading so SQLModel.metadata is populated
import app.models  # noqa: F401


# ── Config ────────────────────────────────────────────────────
TEST_SUBREDDITS = [
"economy",
"AskUS",
"Palestine"
]
MAX_POSTS = 30  # Total posts to scrape


# ══════════════════════════════════════════════════════════════
#  Pipeline helpers
# ══════════════════════════════════════════════════════════════

async def scrape_reddit(subreddits: list[str], max_posts: int) -> list[dict[str, Any]]:
    """Scrape posts from Reddit using the non-API scraper."""
    logger.info("═" * 60)
    logger.info("STEP 1: SCRAPING REDDIT POSTS")
    logger.info("═" * 60)
    logger.info("Subreddits: %s", ", ".join(subreddits))
    logger.info("Max posts: %d", max_posts)

    scraper = RedditScraper(subreddits=subreddits, max_posts=max_posts)
    posts = await scraper.fetch()

    logger.info("✅ Scraped %d relevant posts from Reddit", len(posts))
    
    if not posts:
        import uuid
        run_id = uuid.uuid4().hex[:6]
        logger.warning("No relevant posts scraped. Using mock data for pipeline e2e test.")
        posts = [
            {
                "source": "Reddit",
                "username": "mock_user1",
                "external_post_id": f"test_mock_1_{run_id}",
                "text": "Huge explosion reported in Times Square, New York... many casualties. We need emergency medical aid to the site now! #crisis #bombing",
                "url": "https://www.reddit.com/r/mock/test_mock_1",
                "created_at": datetime.now(timezone.utc).isoformat(),
            },
            {
                "source": "Reddit",
                "username": "mock_user2",
                "external_post_id": f"test_mock_2_{run_id}",
                "text": "Is the stock market crashing? What does this mean for inflation next year? #economy #discussion",
                "url": "https://www.reddit.com/r/mock/test_mock_2",
                "created_at": datetime.now(timezone.utc).isoformat(),
            }
        ]
        
    for i, p in enumerate(posts[:5]):
        logger.info("  [%d] r/… by u/%s: %.80s…", i + 1, p.get("username", "?"), p.get("text", ""))

    return posts


async def run_pipeline_and_store(
    posts: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Process each post through the AI pipeline and persist to DB."""
    logger.info("")
    logger.info("═" * 60)
    logger.info("STEP 2: AI PIPELINE + DATABASE STORAGE")
    logger.info("═" * 60)

    pipeline = PipelineService()
    alert_service = AlertService()

    results: list[dict[str, Any]] = []
    processed = 0
    stored = 0
    duplicates = 0
    errors = 0

    async with async_session_factory() as session:
        for idx, post in enumerate(posts):
            text = post.get("text", "").strip()
            if not text:
                continue

            logger.info("─" * 50)
            logger.info("Processing post %d/%d …", idx + 1, len(posts))
            logger.info("  Text: %.100s…", text)

            try:
                # ── 1. Create source + account + raw_post ─────────
                source = await crud.create_source(session, name=post.get("source", "Reddit"))
                account = await crud.create_account(
                    session,
                    source_id=source.id,
                    username=post.get("username", "anonymous"),
                )
                created_at_str = post.get("created_at")
                if isinstance(created_at_str, str):
                    created_at_dt = datetime.fromisoformat(created_at_str.replace("Z", "+00:00")).replace(tzinfo=None)
                else:
                    created_at_dt = created_at_str

                raw_post, is_new = await crud.create_raw_post(
                    session,
                    source_id=source.id,
                    external_post_id=post.get("external_post_id", f"test_{idx}"),
                    text=text,
                    account_id=account.id,
                    url=post.get("url"),
                    created_at=created_at_dt,
                )

                if not is_new:
                    logger.info("  ⏭  Duplicate post — skipping")
                    duplicates += 1
                    continue

                # ── 2. AI Pipeline ────────────────────────────────
                t0 = time.perf_counter()
                pipeline_result = pipeline.process_text(text)
                elapsed = time.perf_counter() - t0
                logger.info("  ⏱  Pipeline completed in %.2fs", elapsed)

                # ── 3. Store in DB if relevant ────────────────────
                event_id = None
                alert_triggered = False

                if pipeline_result.get("is_relevant"):
                    # Location
                    location_obj = None
                    if pipeline_result.get("location"):
                        location_obj = await crud.create_or_get_location(
                            session,
                            name=pipeline_result["location"],
                            lat=pipeline_result.get("lat"),
                            lon=pipeline_result.get("lon"),
                        )

                    # Crisis Event
                    event = await crud.create_crisis_event(
                        session,
                        raw_post_id=raw_post.id,
                        location_id=location_obj.id if location_obj else None,
                        urgency=pipeline_result["urgency"],
                        confidence=pipeline_result["confidence"],
                        is_aid_request=pipeline_result["is_aid_request"],
                        people_count=pipeline_result.get("people_count"),
                        lat=pipeline_result.get("lat"),
                        lon=pipeline_result.get("lon"),
                    )
                    event_id = event.id

                    # Event Details
                    await crud.create_event_details(
                        session,
                        event_id=event.id,
                        need=pipeline_result.get("need"),
                        additional_context=pipeline_result.get("additional_context"),
                    )

                    # Aid Categories
                    if pipeline_result.get("categories"):
                        await crud.assign_aid_categories(
                            session,
                            event_id=event.id,
                            category_names=pipeline_result["categories"],
                        )

                    # Embedding
                    if pipeline_result.get("embedding"):
                        await crud.store_embedding(
                            session,
                            event_id=event.id,
                            embedding=pipeline_result["embedding"],
                        )

                    stored += 1
                    logger.info("  💾 Stored as crisis_event id=%d", event.id)

                    # Alert evaluation
                    try:
                        alert_ids = await alert_service.evaluate_and_alert(
                            session,
                            event_id=event.id,
                            urgency=pipeline_result["urgency"],
                            confidence=pipeline_result["confidence"],
                            categories=pipeline_result.get("categories"),
                            location=pipeline_result.get("location"),
                        )
                        alert_triggered = len(alert_ids) > 0
                    except Exception:
                        pass  # alerts are optional
                else:
                    logger.info("  ⚪ Not relevant — skipping DB storage")

                processed += 1

                # ── Build result entry ────────────────────────────
                result_entry = {
                    "post_index": idx + 1,
                    "raw_post_id": raw_post.id,
                    "event_id": event_id,
                    "alert_triggered": alert_triggered,
                    "text_preview": text[:120],
                    "pipeline_output": {
                        k: v for k, v in pipeline_result.items() if k != "embedding"
                    },
                    "pipeline_time_sec": round(elapsed, 2),
                }
                results.append(result_entry)

            except Exception as exc:
                logger.error("  ❌ Error: %s", exc, exc_info=True)
                errors += 1

        # Commit all changes
        await session.commit()
        logger.info("")
        logger.info("═" * 60)
        logger.info("DATABASE COMMIT COMPLETE")
        logger.info("═" * 60)

    return results, {
        "processed": processed,
        "stored": stored,
        "duplicates": duplicates,
        "errors": errors,
    }


async def query_stored_events() -> list[dict]:
    """Query all crisis events from the DB to verify storage."""
    logger.info("")
    logger.info("═" * 60)
    logger.info("STEP 3: VERIFYING DATABASE CONTENTS")
    logger.info("═" * 60)

    async with async_session_factory() as session:
        events = await crud.get_events(session, limit=50)
        total = await crud.get_total_events_count(session)
        categories = await crud.get_category_counts(session)

    logger.info("  Total crisis events in DB: %d", total)
    logger.info("  Category breakdown: %s", categories)
    return events, total, categories


def print_final_report(
    posts: list[dict],
    results: list[dict],
    summary: dict,
    events,
    total: int,
    categories: list[dict],
):
    """Print the final output report."""
    print("\n")
    print("╔" + "═" * 78 + "╗")
    print("║" + " AI CRISIS INTELLIGENCE PIPELINE — FINAL REPORT".center(78) + "║")
    print("╚" + "═" * 78 + "╝")

    # ── Scraping summary ─────────────────────────────────────
    print("\n┌─── 📡 REDDIT SCRAPING ───────────────────────────────────┐")
    print(f"│  Subreddits tested:  {', '.join(TEST_SUBREDDITS)}")
    print(f"│  Total posts scraped: {len(posts)}")
    print("└──────────────────────────────────────────────────────────┘")

    # ── Pipeline processing summary ──────────────────────────
    print("\n┌─── 🧠 AI PIPELINE PROCESSING ───────────────────────────┐")
    print(f"│  Processed:   {summary['processed']}")
    print(f"│  Stored in DB: {summary['stored']}")
    print(f"│  Duplicates:  {summary['duplicates']}")
    print(f"│  Errors:      {summary['errors']}")
    print("└──────────────────────────────────────────────────────────┘")

    # ── Database summary ─────────────────────────────────────
    print("\n┌─── 💾 DATABASE STATE ───────────────────────────────────┐")
    print(f"│  Total crisis events: {total}")
    if categories:
        print("│  Aid category breakdown:")
        for cat in categories:
            print(f"│    • {cat['category']}: {cat['count']} events")
    print("└──────────────────────────────────────────────────────────┘")

    # ── Detailed pipeline results ────────────────────────────
    print("\n┌─── 📊 DETAILED PIPELINE RESULTS ─────────────────────────┐")
    for r in results:
        p = r["pipeline_output"]
        print(f"\n  ── Post #{r['post_index']} ──")
        print(f"  Text:        {r['text_preview']}…")
        print(f"  Raw Post ID: {r['raw_post_id']}")
        print(f"  Event ID:    {r['event_id'] or '—'}")
        print(f"  Relevant:    {p.get('is_relevant', False)}")
        print(f"  Aid Request: {p.get('is_aid_request', False)}")
        print(f"  Urgency:     {p.get('urgency', '—')}")
        print(f"  Confidence:  {p.get('confidence', 0):.4f}")
        print(f"  Need:        {p.get('need', '—')}")
        print(f"  Location:    {p.get('location', '—')}")
        print(f"  Lat/Lon:     {p.get('lat', '—')}, {p.get('lon', '—')}")
        print(f"  Categories:  {', '.join(p.get('categories', []))}")
        print(f"  Context:     {(p.get('additional_context') or '—')[:100]}")
        print(f"  Pipeline:    {r['pipeline_time_sec']}s")
        if r["alert_triggered"]:
            print(f"  🚨 ALERT TRIGGERED!")

    print("\n└──────────────────────────────────────────────────────────┘")
    print("\n✅ End-to-end test complete!\n")


# ══════════════════════════════════════════════════════════════
#  Main
# ══════════════════════════════════════════════════════════════

async def main():
    logger.info("🚀 Starting end-to-end pipeline test …")

    # ── Init Database ─────────────────────────────────────────
    logger.info("Initialising database …")
    await init_db()

    # Seed defaults and a test NGO user
    try:
        async with async_session_factory() as session:
            await crud.seed_aid_categories(session)
            await crud.seed_default_sources(session)
            # Create a mock user to receive alerts for testing pipeline integration
            await crud.create_user(session, email="test.ngo@example.com", name="Test NGO", role="NGO")
            await session.commit()
        logger.info("✅ Database ready with seed data (and mock NGO user)")
    except Exception as exc:
        logger.warning("⚠️  Seed skipped: %s", exc)

    # ── 1. Scrape ─────────────────────────────────────────────
    posts = await scrape_reddit(TEST_SUBREDDITS, MAX_POSTS)
    if not posts:
        logger.error("❌ No posts scraped — exiting")
        sys.exit(1)

    # ── 2. Pipeline + DB ──────────────────────────────────────
    results, summary = await run_pipeline_and_store(posts)

    # ── 3. Verify DB contents ─────────────────────────────────
    events, total, categories = await query_stored_events()

    # ── 4. Final report ───────────────────────────────────────
    print_final_report(posts, results, summary, events, total, categories)


if __name__ == "__main__":
    asyncio.run(main())
