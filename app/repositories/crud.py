"""
Repository layer — async CRUD operations for all domain models.

Every function takes an ``AsyncSession`` and returns domain objects.
All inserts maintain referential integrity via FK checks and unique constraints.
"""

from __future__ import annotations

import logging
from typing import Optional, Sequence

from sqlalchemy import func, select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.source import Source
from app.models.account import Account
from app.models.raw_post import RawPost
from app.models.location import Location
from app.models.crisis_event import CrisisEvent
from app.models.aid_category import AidCategory
from app.models.event_aid_map import EventAidMap
from app.models.event_details import EventDetails
from app.models.embedding import EventEmbedding
from app.models.user import User
from app.models.alert import Alert
from app.models.event_ngo_map import EventNGOMap

logger = logging.getLogger(__name__)


# ═══════════════════════════════════════════════════════════════
#  Source
# ═══════════════════════════════════════════════════════════════

async def create_source(
    session: AsyncSession,
    name: str,
    base_url: Optional[str] = None,
) -> Source:
    """Create a Source or return the existing one if name already exists."""
    stmt = select(Source).where(Source.name == name)
    result = await session.execute(stmt)
    source = result.scalar_one_or_none()
    if source:
        return source

    source = Source(name=name, base_url=base_url)
    session.add(source)
    await session.flush()
    return source


# ═══════════════════════════════════════════════════════════════
#  Account
# ═══════════════════════════════════════════════════════════════

async def create_account(
    session: AsyncSession,
    source_id: int,
    username: str,
    external_id: Optional[str] = None,
) -> Account:
    """Create an Account or return existing match by (source_id, username)."""
    stmt = select(Account).where(
        Account.source_id == source_id,
        Account.username == username,
    )
    result = await session.execute(stmt)
    account = result.scalar_one_or_none()
    if account:
        return account

    account = Account(source_id=source_id, username=username, external_id=external_id)
    session.add(account)
    await session.flush()
    return account


# ═══════════════════════════════════════════════════════════════
#  RawPost
# ═══════════════════════════════════════════════════════════════

async def create_raw_post(
    session: AsyncSession,
    source_id: int,
    external_post_id: str,
    text: str,
    account_id: Optional[int] = None,
    url: Optional[str] = None,
    created_at=None,
) -> tuple[RawPost, bool]:
    """Insert a raw post if not already present (dedup by source_id + external_post_id).

    Returns:
        (raw_post, is_new) — ``is_new`` is False if the post already existed.
    """
    stmt = select(RawPost).where(
        RawPost.source_id == source_id,
        RawPost.external_post_id == external_post_id,
    )
    result = await session.execute(stmt)
    existing = result.scalar_one_or_none()
    if existing:
        return existing, False

    raw_post = RawPost(
        source_id=source_id,
        account_id=account_id,
        external_post_id=external_post_id,
        text=text,
        url=url,
        created_at=created_at,
    )
    session.add(raw_post)
    await session.flush()
    return raw_post, True


# ═══════════════════════════════════════════════════════════════
#  Location
# ═══════════════════════════════════════════════════════════════

async def create_or_get_location(
    session: AsyncSession,
    name: str,
    lat: Optional[float] = None,
    lon: Optional[float] = None,
    country: Optional[str] = None,
) -> Location:
    """Get an existing location by (name, lat, lon) or create a new one."""
    stmt = select(Location).where(
        Location.name == name,
        Location.lat == lat,
        Location.lon == lon,
    )
    result = await session.execute(stmt)
    location = result.scalar_one_or_none()
    if location:
        return location

    location = Location(name=name, lat=lat, lon=lon, country=country)
    session.add(location)
    await session.flush()
    return location


# ═══════════════════════════════════════════════════════════════
#  CrisisEvent
# ═══════════════════════════════════════════════════════════════

async def create_crisis_event(
    session: AsyncSession,
    raw_post_id: int,
    location_id: Optional[int] = None,
    urgency: str = "low",
    confidence: float = 0.0,
    is_aid_request: bool = False,
    people_count: Optional[int] = None,
    lat: Optional[float] = None,
    lon: Optional[float] = None,
) -> CrisisEvent:
    """Create a new CrisisEvent linked to a raw post and location."""
    event = CrisisEvent(
        raw_post_id=raw_post_id,
        location_id=location_id,
        urgency=urgency,
        confidence=confidence,
        is_aid_request=is_aid_request,
        people_count=people_count,
        lat=lat,
        lon=lon,
    )
    session.add(event)
    await session.flush()
    return event


# ═══════════════════════════════════════════════════════════════
#  EventDetails
# ═══════════════════════════════════════════════════════════════

async def create_event_details(
    session: AsyncSession,
    event_id: int,
    need: Optional[str] = None,
    additional_context: Optional[str] = None,
) -> EventDetails:
    """Create event details for a crisis event."""
    details = EventDetails(
        event_id=event_id,
        need=need,
        additional_context=additional_context,
    )
    session.add(details)
    await session.flush()
    return details


# ═══════════════════════════════════════════════════════════════
#  AidCategory / EventAidMap
# ═══════════════════════════════════════════════════════════════

async def get_aid_category_by_name(
    session: AsyncSession,
    name: str,
) -> Optional[AidCategory]:
    """Fetch an aid category by name (case-insensitive)."""
    stmt = select(AidCategory).where(func.lower(AidCategory.name) == name.lower())
    result = await session.execute(stmt)
    return result.scalar_one_or_none()


async def assign_aid_categories(
    session: AsyncSession,
    event_id: int,
    category_names: list[str],
) -> list[EventAidMap]:
    """Link a crisis event to one or more aid categories by name.

    Unknown category names are silently skipped.
    """
    mappings: list[EventAidMap] = []
    for cat_name in category_names:
        category = await get_aid_category_by_name(session, cat_name.strip())
        if category is None:
            logger.warning("Unknown aid category: %s — skipping", cat_name)
            continue

        # Check if mapping already exists
        stmt = select(EventAidMap).where(
            EventAidMap.event_id == event_id,
            EventAidMap.category_id == category.id,
        )
        result = await session.execute(stmt)
        if result.scalar_one_or_none():
            continue

        mapping = EventAidMap(event_id=event_id, category_id=category.id)
        session.add(mapping)
        mappings.append(mapping)

    await session.flush()
    return mappings


# ═══════════════════════════════════════════════════════════════
#  Embedding
# ═══════════════════════════════════════════════════════════════

async def store_embedding(
    session: AsyncSession,
    event_id: int,
    embedding: list[float],
) -> EventEmbedding:
    """Store (or replace) the embedding for a crisis event."""
    stmt = select(EventEmbedding).where(EventEmbedding.event_id == event_id)
    result = await session.execute(stmt)
    existing = result.scalar_one_or_none()
    if existing:
        existing.embedding = embedding
        session.add(existing)
        await session.flush()
        return existing

    emb = EventEmbedding(event_id=event_id, embedding=embedding)
    session.add(emb)
    await session.flush()
    return emb


# ═══════════════════════════════════════════════════════════════
#  Semantic Search (pgvector)
# ═══════════════════════════════════════════════════════════════

async def get_similar_events(
    session: AsyncSession,
    query_embedding: list[float],
    top_k: int = 5,
) -> list[dict]:
    """Return the top-k most similar events using pgvector cosine distance.

    Uses raw SQL for the pgvector ``<=>`` operator.
    """
    sql = text("""
        SELECT
            ee.event_id,
            rp.text,
            ce.urgency,
            ce.confidence,
            l.name AS location_name,
            1 - (ee.embedding <=> :query_embedding::vector) AS similarity
        FROM event_embeddings ee
        JOIN crisis_events ce ON ce.id = ee.event_id
        JOIN raw_posts rp ON rp.id = ce.raw_post_id
        LEFT JOIN locations l ON l.id = ce.location_id
        ORDER BY ee.embedding <=> :query_embedding::vector
        LIMIT :top_k
    """)

    result = await session.execute(
        sql,
        {"query_embedding": str(query_embedding), "top_k": top_k},
    )
    rows = result.mappings().all()
    return [dict(row) for row in rows]


# ═══════════════════════════════════════════════════════════════
#  User
# ═══════════════════════════════════════════════════════════════

async def create_user(
    session: AsyncSession,
    email: str,
    name: str,
    role: str = "VOLUNTEER",
) -> User:
    """Create a user or return existing user by email."""
    stmt = select(User).where(User.email == email)
    result = await session.execute(stmt)
    user = result.scalar_one_or_none()
    if user:
        return user

    user = User(email=email, name=name, role=role)
    session.add(user)
    await session.flush()
    return user


async def create_or_get_user(
    session: AsyncSession,
    name: str,
    role: str = "NGO",
) -> User:
    """Check if user exists by name, else create."""
    stmt = select(User).where(func.lower(User.name) == name.lower())
    result = await session.execute(stmt)
    user = result.scalar_one_or_none()
    if user:
        return user

    # Generate a dummy email since it is required by the model
    dummy_email = f"{name.lower().replace(' ', '_')}@system.ngo.local"
    user = User(email=dummy_email, name=name, role=role)
    session.add(user)
    await session.flush()
    return user


async def assign_ngos_to_event(
    session: AsyncSession,
    event_id: int,
    ngo_names: list[str],
) -> list[EventNGOMap]:
    """Loop NGOs, ensure they exist, and insert into event_ngo_map."""
    mappings: list[EventNGOMap] = []
    seen = set()
    for name in ngo_names:
        name_clean = name.strip()
        if not name_clean or name_clean.lower() in seen:
            continue
        seen.add(name_clean.lower())

        user = await create_or_get_user(session, name=name_clean, role="NGO")
        
        # Check mapping
        stmt = select(EventNGOMap).where(
            EventNGOMap.event_id == event_id,
            EventNGOMap.user_id == user.id,
        )
        result = await session.execute(stmt)
        if result.scalar_one_or_none():
            continue

        mapping = EventNGOMap(event_id=event_id, user_id=user.id)
        session.add(mapping)
        mappings.append(mapping)

    await session.flush()
    return mappings


# ═══════════════════════════════════════════════════════════════
#  Alert
# ═══════════════════════════════════════════════════════════════

async def create_alert(
    session: AsyncSession,
    user_id: int,
    event_id: int,
    status: str = "pending",
) -> Alert:
    """Create a new alert record."""
    alert = Alert(user_id=user_id, event_id=event_id, status=status)
    session.add(alert)
    await session.flush()
    return alert


# ═══════════════════════════════════════════════════════════════
#  Queries (for GET endpoints)
# ═══════════════════════════════════════════════════════════════

async def get_events(
    session: AsyncSession,
    urgency: Optional[str] = None,
    category: Optional[str] = None,
    location: Optional[str] = None,
    ngo: Optional[str] = None,
    limit: int = 50,
    offset: int = 0,
) -> Sequence[CrisisEvent]:
    """Fetch crisis events with optional filters on urgency, category, location, and ngo."""
    stmt = select(CrisisEvent)

    if urgency:
        stmt = stmt.where(CrisisEvent.urgency == urgency)

    if location:
        stmt = stmt.join(Location, CrisisEvent.location_id == Location.id).where(
            func.lower(Location.name).contains(location.lower())
        )

    if category:
        stmt = (
            stmt.join(EventAidMap, CrisisEvent.id == EventAidMap.event_id)
            .join(AidCategory, EventAidMap.category_id == AidCategory.id)
            .where(func.lower(AidCategory.name) == category.lower())
        )

    if ngo:
        stmt = (
            stmt.join(EventNGOMap, CrisisEvent.id == EventNGOMap.event_id)
            .join(User, EventNGOMap.user_id == User.id)
            .where(func.lower(User.name) == ngo.lower())
            .where(User.role == "NGO")
        )

    stmt = stmt.order_by(CrisisEvent.created_at.desc()).offset(offset).limit(limit)
    result = await session.execute(stmt)
    return result.scalars().all()


async def get_category_counts(session: AsyncSession) -> list[dict]:
    """Return event counts per aid category for analytics."""
    stmt = (
        select(AidCategory.name, func.count(EventAidMap.event_id).label("count"))
        .join(EventAidMap, AidCategory.id == EventAidMap.category_id)
        .group_by(AidCategory.name)
        .order_by(func.count(EventAidMap.event_id).desc())
    )
    result = await session.execute(stmt)
    return [{"category": row.name, "count": row.count} for row in result.all()]


async def get_total_events_count(session: AsyncSession) -> int:
    """Return total number of crisis events."""
    stmt = select(func.count(CrisisEvent.id))
    result = await session.execute(stmt)
    return result.scalar_one()


# ═══════════════════════════════════════════════════════════════
#  Seed Data
# ═══════════════════════════════════════════════════════════════

async def seed_aid_categories(session: AsyncSession) -> None:
    """Pre-populate the aid_categories table if empty."""
    from app.models.aid_category import DEFAULT_AID_CATEGORIES

    stmt = select(func.count(AidCategory.id))
    result = await session.execute(stmt)
    count = result.scalar_one()
    if count > 0:
        return

    for name in DEFAULT_AID_CATEGORIES:
        session.add(AidCategory(name=name))
    await session.commit()
    logger.info("Seeded %d aid categories", len(DEFAULT_AID_CATEGORIES))


async def seed_default_sources(session: AsyncSession) -> None:
    """Pre-populate default social media sources."""
    defaults = [
        ("reddit", "https://reddit.com"),
        ("twitter", "https://x.com"),
    ]
    for name, url in defaults:
        await create_source(session, name=name, base_url=url)
    await session.commit()
    logger.info("Seeded default sources")
