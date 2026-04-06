import asyncio
import logging
from app.services.alert_service import _send_email_async

logging.basicConfig(level=logging.INFO)

async def test_email():
    print("Testing async email dispatch...")
    await _send_email_async(
        to_email="test.ngo@example.com",
        event_id=999,
        urgency="high",
        confidence=0.99
    )
    print("Test finished.")

if __name__ == "__main__":
    asyncio.run(test_email())
