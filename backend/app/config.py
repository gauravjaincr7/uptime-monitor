from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    database_url: str = "postgresql://uptime:uptime@db:5432/uptime"
    check_interval_seconds: int = 60
    request_timeout_seconds: float = 10.0

    class Config:
        env_file = ".env"


settings = Settings()
