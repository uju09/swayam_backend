import asyncio
from sqlalchemy.ext.asyncio import create_async_engine
from sqlalchemy import text
from app.core.config import settings

async def main():
    engine = create_async_engine(settings.DATABASE_URL)
    async with engine.begin() as conn:
        try:
            await conn.execute(text("ALTER TABLE crisis_events ADD COLUMN IF NOT EXISTS lat FLOAT"))
            await conn.execute(text("ALTER TABLE crisis_events ADD COLUMN IF NOT EXISTS lon FLOAT"))
            print("Successfully added lat/lon columns")
        except Exception as e:
            print("Error altering table:", e)

asyncio.run(main())
