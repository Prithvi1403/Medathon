"""Application configuration for TumorTwin 4D backend."""

from pathlib import Path
from typing import List
from pydantic_settings import BaseSettings, SettingsConfigDict


BASE_DIR = Path(__file__).resolve().parent.parent.parent
PROJECT_ROOT = BASE_DIR.parent
DEFAULT_DATA_DIR = PROJECT_ROOT / "data"


class Settings(BaseSettings):
    """Runtime settings loaded from environment or .env file."""

    APP_NAME: str = "TumorTwin 4D API"
    APP_VERSION: str = "0.1.0"
    ENVIRONMENT: str = "development"
    SEED_DEMO_DATA: bool = True
    ENABLE_PARITY_DEMO_BUNDLE: bool = True
    HOST: str = "127.0.0.1"
    PORT: int = 8000
    DATABASE_URL: str = f"sqlite:///{(DEFAULT_DATA_DIR / 'tumortwin.db').as_posix()}"
    DATA_DIR: str = str(DEFAULT_DATA_DIR)
    CORS_ORIGINS: str = "http://localhost:5173,http://127.0.0.1:5173"
    LOG_LEVEL: str = "INFO"

    model_config = SettingsConfigDict(
        env_file=str(BASE_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @property
    def cors_origins_list(self) -> List[str]:
        return [origin.strip() for origin in self.CORS_ORIGINS.split(",") if origin.strip()]


settings = Settings()
