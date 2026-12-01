"""Typed, centralized configuration for DIGIFLOW.

The settings object is deliberately side-effect free: it reads environment variables
and optional dotenv files, but does not connect to a database, MinIO or an AI provider.
Provider-specific secrets are validated only when that provider is requested.
"""

from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path
from typing import Literal

from dotenv import load_dotenv
from pydantic import Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parents[1]
PROJECT_DIR = BACKEND_DIR.parent


def _load_dotenv_files() -> None:
    """Load project dotenv files before modules create clients/engines.

    Existing process variables always win. Loading is intentionally silent and never
    logs values. The local backend/.env is supported for the current repository layout;
    the root .env is also accepted for conventional deployments.
    """

    if os.getenv("PYTHON_DOTENV_DISABLED", "").lower() not in {"1", "true", "yes"}:
        load_dotenv(BACKEND_DIR / ".env", override=False)
        load_dotenv(PROJECT_DIR / ".env", override=False)


_load_dotenv_files()


class Settings(BaseSettings):
    """All runtime configuration used by the active application flow."""

    model_config = SettingsConfigDict(
        env_file=None,
        extra="ignore",
        case_sensitive=False,
        populate_by_name=True,
        validate_default=True,
        enable_decoding=False,
    )

    # Application / API
    app_env: Literal["development", "test", "staging", "production"] = Field(
        default="development", validation_alias="APP_ENV"
    )
    app_name: str = Field(default="DIGIFLOW API", validation_alias="APP_NAME")
    app_version: str = Field(default="1.0.0", validation_alias="APP_VERSION")
    api_host: str = Field(default="0.0.0.0", validation_alias="API_HOST")
    api_port: int = Field(default=8000, validation_alias="API_PORT", ge=1, le=65535)
    cors_origins: list[str] = Field(
        default_factory=lambda: ["http://localhost:3000", "http://localhost:5173"],
        validation_alias="CORS_ORIGINS",
    )

    # Database and object storage
    database_url: str = Field(
        default="postgresql://localhost:5432/digiflow",
        validation_alias="DATABASE_URL",
    )
    minio_endpoint: str = Field(default="localhost:9000", validation_alias="MINIO_ENDPOINT")
    minio_access_key: str = Field(default="", validation_alias="MINIO_ACCESS_KEY")
    minio_secret_key: SecretStr = Field(default=SecretStr(""), validation_alias="MINIO_SECRET_KEY")
    minio_bucket: str = Field(default="documents", validation_alias="MINIO_BUCKET")
    minio_secure: bool = Field(default=False, validation_alias="MINIO_SECURE")

    # AI providers
    llm_provider: Literal["openai", "ollama"] = Field(default="openai", validation_alias="LLM_PROVIDER")
    llm_model: str = Field(default="gpt-4o", validation_alias="LLM_MODEL")
    openai_api_key: SecretStr | None = Field(default=None, validation_alias="OPENAI_API_KEY")
    ollama_base_url: str = Field(default="http://localhost:11434", validation_alias="OLLAMA_BASE_URL")
    llm_timeout_seconds: float = Field(default=120.0, validation_alias="LLM_TIMEOUT_SECONDS", gt=0)
    llm_max_retries: int = Field(default=3, validation_alias="LLM_MAX_RETRIES", ge=0, le=10)
    embedding_provider: Literal["openai", "huggingface"] = Field(
        default="openai", validation_alias="EMBEDDING_PROVIDER"
    )
    embedding_model: str = Field(default="text-embedding-3-small", validation_alias="EMBEDDING_MODEL")
    chroma_openai_api_key: SecretStr | None = Field(default=None, validation_alias="CHROMA_OPENAI_API_KEY")

    # Paths and ingestion
    chroma_persist_dir: Path = Field(default=Path("./chroma_db"), validation_alias="CHROMA_PERSIST_DIR")
    upload_dir: Path = Field(default=Path("./uploads"), validation_alias="UPLOAD_DIR")
    catalog_path: Path = Field(default=Path("data/products/catalog.json"), validation_alias="CATALOG_PATH")
    knowledge_base_prefix: str = Field(default="knowledge_base/", validation_alias="KNOWLEDGE_BASE_PREFIX")
    max_file_size_mb: int = Field(default=20, validation_alias="MAX_FILE_SIZE_MB", gt=0)
    chunk_size: int = Field(default=800, validation_alias="CHUNK_SIZE", gt=0)
    chunk_overlap: int = Field(default=120, validation_alias="CHUNK_OVERLAP", ge=0)
    ocr_engine: str = Field(default="tesseract", validation_alias="OCR_ENGINE")
    ocr_language: str = Field(default="fra", validation_alias="OCR_LANGUAGE")

    # Local document extraction engine
    extraction_engine: Literal["docling", "legacy"] = Field(default="docling", validation_alias="EXTRACTION_ENGINE")
    extraction_device: Literal["cpu", "mps", "auto"] = Field(default="cpu", validation_alias="EXTRACTION_DEVICE")
    extraction_artifacts_path: Path | None = Field(
        default=Path("experiments/document_extraction/models"),
        validation_alias="EXTRACTION_ARTIFACTS_PATH",
    )
    extraction_docling_python: Path | None = Field(
        default=Path("experiments/document_extraction/.venv/bin/python"),
        validation_alias="EXTRACTION_DOCLING_PYTHON",
    )
    extraction_timeout_seconds: float = Field(default=300.0, validation_alias="EXTRACTION_TIMEOUT_SECONDS", gt=0)
    extraction_allow_cpu_fallback: bool = Field(default=True, validation_alias="EXTRACTION_ALLOW_CPU_FALLBACK")
    extraction_fallback_legacy: bool = Field(default=True, validation_alias="EXTRACTION_FALLBACK_LEGACY")

    # Persistent document ingestion worker
    ingestion_auto_enqueue: bool = Field(default=False, validation_alias="INGESTION_AUTO_ENQUEUE")
    ingestion_lease_seconds: int = Field(default=300, validation_alias="INGESTION_LEASE_SECONDS", gt=0)
    ingestion_poll_interval_seconds: float = Field(
        default=1.0, validation_alias="INGESTION_POLL_INTERVAL_SECONDS", gt=0
    )
    ingestion_max_attempts: int = Field(default=3, validation_alias="INGESTION_MAX_ATTEMPTS", ge=1, le=20)
    ingestion_retry_backoff_seconds: float = Field(
        default=5.0, validation_alias="INGESTION_RETRY_BACKOFF_SECONDS", ge=0
    )
    ingestion_worker_concurrency: int = Field(default=1, validation_alias="INGESTION_WORKER_CONCURRENCY", ge=1, le=32)
    ingestion_artifact_prefix: str = Field(
        default="extraction-artifacts/", validation_alias="INGESTION_ARTIFACT_PREFIX"
    )

    # Logging
    log_level: str = Field(default="INFO", validation_alias="LOG_LEVEL")
    log_format: Literal["text", "json"] = Field(default="text", validation_alias="LOG_FORMAT")

    @field_validator("cors_origins", mode="before")
    @classmethod
    def parse_cors_origins(cls, value: object) -> list[str]:
        if isinstance(value, str):
            return [origin.strip() for origin in value.split(",") if origin.strip()]
        return list(value) if isinstance(value, (list, tuple, set)) else []

    def require_openai_key(self, purpose: str = "OpenAI") -> str:
        """Return an OpenAI key or raise a safe, actionable configuration error."""
        key = self.openai_api_key or self.chroma_openai_api_key
        if key is None or not key.get_secret_value().strip():
            raise RuntimeError(
                f"{purpose} is configured to use OpenAI, but no API key is configured. "
                "Set OPENAI_API_KEY (or CHROMA_OPENAI_API_KEY for Chroma embeddings), "
                "or choose a local/provider alternative."
            )
        return key.get_secret_value()

    def validate_llm(self) -> None:
        if self.llm_provider == "openai":
            self.require_openai_key("LLM")

    def validate_embeddings(self) -> None:
        if self.embedding_provider == "openai":
            self.require_openai_key("Embeddings")

    def require_minio_credentials(self) -> tuple[str, str]:
        if not self.minio_access_key.strip() or not self.minio_secret_key.get_secret_value().strip():
            raise RuntimeError("MinIO is configured but MINIO_ACCESS_KEY and MINIO_SECRET_KEY are missing.")
        return self.minio_access_key, self.minio_secret_key.get_secret_value()

    def resolve_path(self, path: Path) -> Path:
        """Resolve a configured relative path against the backend working directory."""
        return path if path.is_absolute() else BACKEND_DIR / path


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()


def reset_settings() -> None:
    """Clear the cached settings instance for tests."""
    get_settings.cache_clear()
