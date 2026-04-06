"""
Models package — exposes all SQLModel table classes for convenient imports.
"""

from app.models.source import Source  # noqa: F401
from app.models.account import Account  # noqa: F401
from app.models.raw_post import RawPost  # noqa: F401
from app.models.location import Location  # noqa: F401
from app.models.crisis_event import CrisisEvent  # noqa: F401
from app.models.aid_category import AidCategory  # noqa: F401
from app.models.event_aid_map import EventAidMap  # noqa: F401
from app.models.event_details import EventDetails  # noqa: F401
from app.models.embedding import EventEmbedding  # noqa: F401
from app.models.user import User  # noqa: F401
from app.models.alert import Alert  # noqa: F401
from app.models.user_preferences import UserPreferences  # noqa: F401
from app.models.event_ngo_map import EventNGOMap  # noqa: F401

__all__ = [
    "Source",
    "Account",
    "RawPost",
    "Location",
    "CrisisEvent",
    "AidCategory",
    "EventAidMap",
    "EventDetails",
    "EventEmbedding",
    "User",
    "Alert",
    "UserPreferences",
    "EventNGOMap",
]
