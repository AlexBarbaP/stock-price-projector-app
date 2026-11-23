from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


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
    # The identity domain's IDLE_TIMEOUT (30 min); only tests override it (spec 01, GD 3).
    session_idle_timeout_seconds: int = Field(default=1800, gt=0)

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
