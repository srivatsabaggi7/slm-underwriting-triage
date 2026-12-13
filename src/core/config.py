"""Application settings loaded from environment variables and .env files."""

from functools import lru_cache
from typing import Optional

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Strongly-typed runtime settings for the underwriting triage engine."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # Google AI Studio Free Tier
    gemini_api_key: Optional[str] = Field(default=None, alias="GEMINI_API_KEY")

    # LangSmith Observability
    langsmith_tracing: bool = Field(default=True, alias="LANGSMITH_TRACING")
    langsmith_endpoint: str = Field(
        default="https://api.smith.langchain.com",
        alias="LANGSMITH_ENDPOINT",
    )
    langsmith_api_key: Optional[str] = Field(default=None, alias="LANGSMITH_API_KEY")
    langsmith_project: str = Field(
        default="slm-underwriting-triage",
        alias="LANGSMITH_PROJECT",
    )

    # Databases & Vector Store
    database_url: str = Field(
        default="postgresql+asyncpg://underwriter:underwriter_pass@localhost:5432/triage_db",
        alias="DATABASE_URL",
    )
    langgraph_checkpoint_db_uri: str = Field(
        default="postgresql://underwriter:underwriter_pass@localhost:5432/triage_db",
        alias="LANGGRAPH_CHECKPOINT_DB_URI",
    )
    qdrant_url: str = Field(default="http://localhost:6333", alias="QDRANT_URL")

    # Models
    primary_slm_model: str = Field(
        default="gemini-3.5-flash-lite",
        alias="PRIMARY_SLM_MODEL",
    )
    fallback_slm_model: str = Field(
        default="gemma-4-26b-a4b-it",
        alias="FALLBACK_SLM_MODEL",
    )
    embedding_model: str = Field(default="gemini-embedding-001", alias="EMBEDDING_MODEL")

    # Operational guardrails & determinism constants
    reference_year: int = 2026
    max_retry_attempts: int = 3
    min_page_char_density: float = 150.0
    tiv_tolerance_usd: float = 1.0
    live_llm_rate_limit_delay_sec: float = 2.5
    upload_dir: str = "data/uploads"
    cors_origins: list[str] = Field(
        default_factory=lambda: ["http://localhost:5173", "http://localhost:3000"]
    )


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return cached application settings."""
    return Settings()
