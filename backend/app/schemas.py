from datetime import datetime

from pydantic import BaseModel, HttpUrl, field_validator


class UrlCreate(BaseModel):
    url: HttpUrl

    @field_validator("url")
    @classmethod
    def normalize_url(cls, value: HttpUrl) -> str:
        return str(value)


class HealthCheckRead(BaseModel):
    id: int
    status_code: int | None
    response_time_ms: float | None
    is_up: bool
    checked_at: datetime

    model_config = {"from_attributes": True}


class MonitoredUrlRead(BaseModel):
    id: int
    url: str
    created_at: datetime
    latest_check: HealthCheckRead | None = None

    model_config = {"from_attributes": True}
