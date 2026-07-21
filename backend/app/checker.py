import asyncio
import logging

from app.config import settings
from app.crud import list_urls, ping_url, record_check
from app.database import SessionLocal

logger = logging.getLogger(__name__)


async def run_health_checks() -> None:
    db = SessionLocal()
    try:
        urls = list_urls(db)
        for monitored in urls:
            status_code, response_time_ms, is_up = await ping_url(monitored.url)
            record_check(db, monitored.id, status_code, response_time_ms, is_up)
            logger.info(
                "Checked %s -> %s (%sms)",
                monitored.url,
                "up" if is_up else "down",
                response_time_ms,
            )
    finally:
        db.close()


async def checker_loop() -> None:
    while True:
        try:
            await run_health_checks()
        except Exception:
            logger.exception("Health check loop failed")
        await asyncio.sleep(settings.check_interval_seconds)
