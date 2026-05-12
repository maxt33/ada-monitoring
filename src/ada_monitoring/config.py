"""Settings for ada-monitoring."""

from __future__ import annotations

from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    monitoring_db_url: str = Field("", alias="MONITORING_DB_URL")
    monitoring_port: int = Field(8098, alias="MONITORING_PORT")
    monitoring_log_level: str = Field("INFO", alias="MONITORING_LOG_LEVEL")
    monitoring_internal_jwt_secret: str = Field("", alias="MONITORING_INTERNAL_JWT_SECRET")
    monitoring_internal_jwt_issuer: str = Field("ada-monitoring", alias="MONITORING_INTERNAL_JWT_ISSUER")
    github_token: str = Field("", alias="GITHUB_TOKEN")
    sentry_api_token: str = Field("", alias="SENTRY_API_TOKEN")
    vercel_api_token: str = Field("", alias="VERCEL_API_TOKEN")


@lru_cache
def get_settings() -> Settings:
    return Settings()


def clear_settings_cache() -> None:
    get_settings.cache_clear()
