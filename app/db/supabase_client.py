"""
NeonDB connection helper (replaces the old Supabase client).

All DB access goes through SQLAlchemy's async engine defined in
app.core.database. This module is kept for import compatibility.
"""

from app.core.database import engine, get_session, init_db

__all__ = ["engine", "get_session", "init_db"]
