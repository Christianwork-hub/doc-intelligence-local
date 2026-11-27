"""Application settings — loaded from environment / .env file."""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # Ollama
    ollama_base_url: str = "http://localhost:11434"
    ollama_llm_model: str = "llama3.2:3b"
    ollama_embed_model: str = "nomic-embed-text"

    # Qdrant
    qdrant_mode: Literal["local", "server"] = "local"
    qdrant_path: Path = Path("data/qdrant")
    qdrant_host: str = "localhost"
    qdrant_port: int = 6333
    qdrant_collection: str = "doc_intelligence"

    # Database
    database_url: str = "sqlite+aiosqlite:///./data/doc_intelligence.db"

    # Application
    app_env: str = "development"
    log_level: str = "INFO"
    secret_key: str = "change-me-in-production"
    max_upload_mb: int = 50

    # Guardrails
    confidence_threshold: float = 0.35
    max_prompt_tokens: int = 3000
    injection_patterns: str = "ignore previous,disregard,forget your instructions,act as"

    # Derived
    @property
    def upload_dir(self) -> Path:
        p = Path("data/uploads")
        p.mkdir(parents=True, exist_ok=True)
        return p

    @property
    def injection_pattern_list(self) -> list[str]:
        return [p.strip().lower() for p in self.injection_patterns.split(",") if p.strip()]

    @property
    def max_upload_bytes(self) -> int:
        return self.max_upload_mb * 1024 * 1024


@lru_cache
def get_settings() -> Settings:
    return Settings()
