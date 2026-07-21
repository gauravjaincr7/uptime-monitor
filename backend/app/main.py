import asyncio
import logging
import time
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, HTTPException, status
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session

from app.checker import checker_loop, run_health_checks
from app.crud import (
    create_url,
    delete_url,
    get_latest_check,
    list_urls,
    ping_url,
    record_check,
)
from app.database import Base, engine, get_db
from app.schemas import MonitoredUrlRead, UrlCreate

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


def wait_for_database(max_attempts: int = 30, delay_seconds: float = 1.0) -> None:
    for attempt in range(1, max_attempts + 1):
        try:
            Base.metadata.create_all(bind=engine)
            return
        except OperationalError:
            if attempt == max_attempts:
                raise
            logger.warning("Database not ready (attempt %s/%s)", attempt, max_attempts)
            time.sleep(delay_seconds)


@asynccontextmanager
async def lifespan(app: FastAPI):
    wait_for_database()
    await run_health_checks()
    task = asyncio.create_task(checker_loop())
    yield
    task.cancel()
    try:
        await task
    except asyncio.CancelledError:
        pass


app = FastAPI(title="Uptime Monitor API", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/urls", response_model=list[MonitoredUrlRead])
def get_urls(db: Session = Depends(get_db)):
    urls = list_urls(db)
    result = []
    for monitored in urls:
        latest = get_latest_check(db, monitored.id)
        result.append(
            MonitoredUrlRead(
                id=monitored.id,
                url=monitored.url,
                created_at=monitored.created_at,
                latest_check=latest,
            )
        )
    return result


@app.post("/urls", response_model=MonitoredUrlRead, status_code=status.HTTP_201_CREATED)
async def register_url(payload: UrlCreate, db: Session = Depends(get_db)):
    existing = list_urls(db)
    if any(item.url == payload.url for item in existing):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="URL is already being monitored",
        )

    monitored = create_url(db, payload.url)
    status_code, response_time_ms, is_up = await ping_url(monitored.url)
    latest = record_check(db, monitored.id, status_code, response_time_ms, is_up)
    return MonitoredUrlRead(
        id=monitored.id,
        url=monitored.url,
        created_at=monitored.created_at,
        latest_check=latest,
    )


@app.delete("/urls/{url_id}", status_code=status.HTTP_204_NO_CONTENT)
def remove_url(url_id: int, db: Session = Depends(get_db)):
    if not delete_url(db, url_id):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="URL not found")
