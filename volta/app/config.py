from functools import lru_cache

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


def _empty_to_none(v: str | None) -> str | None:
    if v is None or (isinstance(v, str) and not v.strip()):
        return None
    return v


class Settings(BaseSettings):
    """Runtime configuration from environment (see `.env.example`)."""

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_name: str = "Volta API"
    log_level: str = "INFO"
    cors_origins: str = "http://localhost:3000"
    """Comma-separated browser origins; never use `*` with credentials."""

    volta_api_token: str | None = None
    """When set, destructive/sensitive routes require matching Bearer or X-Volta-Token."""

    sensitive_require_named_actor: bool = True
    """If true and `volta_api_token` is unset, sensitive routes require non-anonymous X-Volta-Actor."""

    rate_limit_uploads_per_minute: int = Field(default=30, ge=0, le=10_000)
    rate_limit_search_per_minute: int = Field(default=120, ge=0, le=10_000)
    rate_limit_review_per_minute: int = Field(default=60, ge=0, le=10_000)

    database_url: str | None = None
    qdrant_url: str | None = None

    stt_service_url: str | None = None
    tts_service_url: str | None = None
    llm_service_url: str | None = None
    embedder_service_url: str | None = None
    reranker_service_url: str | None = None
    rules_engine_url: str | None = None
    review_engine_url: str | None = None

    health_check_timeout_s: float = Field(default=0.75, ge=0.1, le=30.0)
    app_config_local_path: str = "data/app_config.json"
    export_base_path: str = "data/exports"
    documents_base_path: str = "data/documents"
    knowledge_max_upload_bytes: int = Field(default=52428800, ge=64, le=536870912)  # default 50 MiB, max 512 MiB
    knowledge_embedding_dim: int = Field(default=1024, ge=64, le=4096)

    @field_validator("volta_api_token", mode="before")
    @classmethod
    def empty_volta_token(cls, v: str | None) -> str | None:
        return _empty_to_none(v)

    @field_validator(
        "database_url",
        "qdrant_url",
        "stt_service_url",
        "tts_service_url",
        "llm_service_url",
        "embedder_service_url",
        "reranker_service_url",
        "rules_engine_url",
        "review_engine_url",
        mode="before",
    )
    @classmethod
    def coerce_empty_urls(cls, v: str | None) -> str | None:
        return _empty_to_none(v)


@lru_cache
def get_settings() -> Settings:
    return Settings()


def clear_settings_cache() -> None:
    get_settings.cache_clear()
