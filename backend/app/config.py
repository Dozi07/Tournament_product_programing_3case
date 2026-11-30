from __future__ import annotations

from functools import lru_cache
from pathlib import Path

import yaml
from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

PROJECT_ROOT = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=PROJECT_ROOT / ".env", extra="ignore")

    database_url: str = "postgresql+psycopg://reconciliation:reconciliation@localhost:5432/reconciliation"
    upload_dir: Path = PROJECT_ROOT / "data" / "uploads"
    max_upload_bytes: int = 50 * 1024 * 1024
    rules_version: str = "1.0.0"
    cors_origins: list[str] = ["http://localhost:5173"]
    worker_poll_seconds: float = 2.0
    local_actor: str = "local-operator"
    log_level: str = "INFO"

    @field_validator("cors_origins", mode="before")
    @classmethod
    def parse_origins(cls, value: object) -> object:
        if isinstance(value, str):
            return [item.strip() for item in value.split(",") if item.strip()]
        return value


@lru_cache
def get_settings() -> Settings:
    return Settings()


@lru_cache
def source_config() -> dict:
    path = PROJECT_ROOT / "config" / "sources.yaml"
    with path.open(encoding="utf-8") as handle:
        return yaml.safe_load(handle)


@lru_cache
def reconciliation_config() -> dict:
    path = PROJECT_ROOT / "config" / "reconciliation.yaml"
    with path.open(encoding="utf-8") as handle:
        return yaml.safe_load(handle)
