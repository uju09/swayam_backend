"""
API routes package — includes all route sub-modules.
"""

from fastapi import APIRouter

from app.api.routes.ingest import router as ingest_router
from app.api.routes.raw_posts import router as raw_posts_router
from app.api.routes.events import router as events_router
from app.api.routes.analytics import router as analytics_router
from app.api.routes.alerts import router as alerts_router
from app.api.routes.search import router as search_router
from app.api.routes.users import router as users_router

api_router = APIRouter()

api_router.include_router(ingest_router, tags=["Ingestion"])
api_router.include_router(raw_posts_router, tags=["Raw Posts"])
api_router.include_router(events_router, tags=["Events"])
api_router.include_router(analytics_router, tags=["Analytics"])
api_router.include_router(alerts_router, tags=["Alerts"])
api_router.include_router(search_router, tags=["Search"])
api_router.include_router(users_router, tags=["Users"])

