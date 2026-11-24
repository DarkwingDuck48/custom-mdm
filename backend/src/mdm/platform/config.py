"""Конфигурация приложения (pydantic-settings)."""

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Настройки приложения, читаемые из окружения (префикс ``MDM_``) и ``.env``."""

    model_config = SettingsConfigDict(
        env_prefix="MDM_",
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "Custom MDM"
    version: str = "0.0.1"
    environment: str = "development"
    debug: bool = False

    # Префикс, под которым монтируются роутеры API.
    api_prefix: str = "/api"

    # Операционный стор и Redis (см. docs/architecture/04-deployment-and-plugins.md).
    database_url: str = "postgresql+asyncpg://mdm:mdm@localhost:5432/mdm"
    redis_url: str = "redis://localhost:6379/0"

    # Разрешённые источники CORS (для локальной разработки без прокси).
    cors_origins: list[str] = []


@lru_cache
def get_settings() -> Settings:
    """Возвращает единственный экземпляр настроек (кэшируется на процесс)."""

    return Settings()
