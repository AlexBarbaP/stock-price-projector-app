from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

from app.identity.domain.session import IDLE_TIMEOUT


class Settings(BaseSettings):
    """Environment-driven settings. Names match `.env.example`."""

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    db_host: str = "127.0.0.1"
    db_port: int = 5432
    db_name: str = "projector"
    db_user: str = "projector"
    db_password: str  # required: no default, a missing value must fail loudly
    database_url: str | None = Field(default=None, description="Overrides the DB_* parts")
    db_ready_timeout_seconds: float = 2.0
    log_level: str = "INFO"
    # Defaults from the identity domain's IDLE_TIMEOUT; only tests override it (spec 01, GD 3).
    session_idle_timeout_seconds: int = Field(default=int(IDLE_TIMEOUT.total_seconds()), gt=0)
    # Event dispatcher (spec 02, Grill Decisions 1 and 2): configuration, not owner settings.
    # Tests turn the background task off and drive `Dispatcher.run_once()` themselves.
    events_dispatcher_enabled: bool = True
    events_max_attempts: int = Field(default=5, gt=0)
    events_backoff_base_seconds: float = Field(default=1, gt=0)
    events_backoff_cap_seconds: float = Field(default=300, gt=0)
    events_poll_interval_seconds: float = Field(default=5, gt=0)

    # Market data scheduler (spec 03, ticket 13): the daily price job, the catch-up at startup and
    # the backfill jobs. Off in tests (`tests/conftest.py`); a test turns it on explicitly.
    marketdata_scheduler_enabled: bool = True
    # Provider resilience (spec 03, ticket 08): calls per Europe/Amsterdam day (configuration).
    marketdata_daily_request_budget: int = Field(default=500, gt=0)
    # `fake` is a canned, offline provider for the e2e gate stack (`MARKET_DATA_PROVIDER=fake`).
    market_data_provider: Literal["yahoo", "fake"] = "yahoo"

    @property
    def sqlalchemy_url(self) -> str:
        if self.database_url:
            return self.database_url
        return (
            f"postgresql+asyncpg://{self.db_user}:{self.db_password}"
            f"@{self.db_host}:{self.db_port}/{self.db_name}"
        )


def load_settings() -> Settings:
    """Settings from the environment and `.env`; the one place that tolerates pyright's view."""
    # db_password is required and read from the environment, which pyright cannot see.
    return Settings()  # pyright: ignore[reportCallIssue]
