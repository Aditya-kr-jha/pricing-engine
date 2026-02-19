from functools import lru_cache
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "Pricing Engine API"
    app_env: str = "dev"
    database_url: str = Field(
        default="sqlite+aiosqlite:///./pricing_engine.db",
        description="Async SQLAlchemy URL. Preferred: postgresql+asyncpg://...",
    )
    models_dir: Path = Path("models")
    shap_dir: Path = Path("models/shap")
    data_dir: Path = Path("data")

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    def sync_database_url(self) -> str:
        """Return a sync-compatible URL for offline scripts."""
        if self.database_url.startswith("postgresql+asyncpg://"):
            return self.database_url.replace("postgresql+asyncpg://", "postgresql+psycopg://", 1)
        if self.database_url.startswith("sqlite+aiosqlite://"):
            return self.database_url.replace("sqlite+aiosqlite://", "sqlite://", 1)
        return self.database_url


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()

