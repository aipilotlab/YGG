from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env", env_file_encoding="utf-8", extra="ignore"
    )

    app_name: str = "YGG Booking Intelligence"
    environment: str = "development"
    log_level: str = "INFO"
    database_url: str = "sqlite:///./ygg.db"
    admin_username: str = "admin"
    admin_password: str = "change-me"
    cors_origins: str = "http://localhost:3000"
    upload_dir: Path = Path("uploads")
    max_upload_mb: int = 50
    disappearance_threshold: int = 2

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
