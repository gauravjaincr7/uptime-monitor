import time

import httpx
from sqlalchemy import desc
from sqlalchemy.orm import Session

from app.config import settings
from app.models import HealthCheck, MonitoredUrl


def create_url(db: Session, url: str) -> MonitoredUrl:
    monitored = MonitoredUrl(url=url)
    db.add(monitored)
    db.commit()
    db.refresh(monitored)
    return monitored


def list_urls(db: Session) -> list[MonitoredUrl]:
    return db.query(MonitoredUrl).order_by(MonitoredUrl.id).all()


def get_url(db: Session, url_id: int) -> MonitoredUrl | None:
    return db.query(MonitoredUrl).filter(MonitoredUrl.id == url_id).first()


def delete_url(db: Session, url_id: int) -> bool:
    monitored = get_url(db, url_id)
    if not monitored:
        return False
    db.delete(monitored)
    db.commit()
    return True


def get_latest_check(db: Session, url_id: int) -> HealthCheck | None:
    return (
        db.query(HealthCheck)
        .filter(HealthCheck.url_id == url_id)
        .order_by(desc(HealthCheck.checked_at))
        .first()
    )


def record_check(
    db: Session,
    url_id: int,
    status_code: int | None,
    response_time_ms: float | None,
    is_up: bool,
) -> HealthCheck:
    check = HealthCheck(
        url_id=url_id,
        status_code=status_code,
        response_time_ms=response_time_ms,
        is_up=is_up,
    )
    db.add(check)
    db.commit()
    db.refresh(check)
    return check


async def ping_url(url: str) -> tuple[int | None, float | None, bool]:
    start = time.perf_counter()
    try:
        async with httpx.AsyncClient(
            follow_redirects=True,
            timeout=settings.request_timeout_seconds,
        ) as client:
            response = await client.get(url)
        elapsed_ms = (time.perf_counter() - start) * 1000
        is_up = 200 <= response.status_code < 400
        return response.status_code, round(elapsed_ms, 2), is_up
    except (httpx.RequestError, httpx.TimeoutException):
        elapsed_ms = (time.perf_counter() - start) * 1000
        return None, round(elapsed_ms, 2), False
