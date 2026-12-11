"""
Application configuration — loaded once at startup from environment variables.
Pydantic Settings validates and coerces every field.
"""

from __future__ import annotations

from functools import lru_cache
from typing import List

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # Gemini
    gemini_api_key: str = ""
    gemini_model: str = "gemini-4-hydrogen"

    # Supabase
    supabase_url: str = ""
    supabase_key: str = ""  # anon key
    supabase_service_role_key: str = ""
    supabase_jwt_secret: str = ""

    # Firecrawl
    firecrawl_api_key: str = ""

    # CORS
    allowed_origins: str = "http://localhost:5173,http://localhost:3000"

    # App
    app_env: str = "development"
    secret_key: str = "change_this_in_production"
    debug: bool = True

    # Embedding model
    embedding_model: str = "all-MiniLM-L6-v2"
    embedding_dim: int = 384

    # Chunking
    chunk_size_words: int = 300
    chunk_overlap_words: int = 50

    # Browser agent
    browser_timeout_seconds: int = 15

    # Notification scheduler interval (minutes)
    notification_check_interval_minutes: int = 5

    @property
    def cors_origins(self) -> List[str]:
        return [o.strip() for o in self.allowed_origins.split(",") if o.strip()]


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
