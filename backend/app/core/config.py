from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Runtime configuration, read from environment variables / backend/.env."""

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_name: str = "MH Companion API"
    environment: str = "development"

    # Postgres (Supabase). Use the pooler URL in transaction mode, with the
    # asyncpg driver: postgresql+asyncpg://user:pass@host:6543/postgres
    database_url: str = "postgresql+asyncpg://postgres:postgres@127.0.0.1:54322/postgres"

    # Supabase Auth
    supabase_url: str = "http://127.0.0.1:54321"
    # Only for projects still on the legacy shared HS256 secret. Leave empty to
    # verify with the project's asymmetric keys (JWKS), which is the default.
    supabase_jwt_secret: str = ""
    jwt_audience: str = "authenticated"

    # Bumped whenever the terms / privacy text changes; students re-consent.
    current_policy_version: str = "2026-11-v1"

    # Chat companion (Step 5).
    # "claude": replies from the Claude API (needs ANTHROPIC_API_KEY).
    # "extractive": no LLM; answers quote the best matching college document.
    # "claude" without a key falls back to "extractive" at startup.
    llm_provider: Literal["claude", "extractive"] = "claude"
    anthropic_api_key: str = ""
    llm_model: str = "claude-opus-5-5"
    # Alternative to ANTHROPIC_API_KEY: Claude through OpenRouter (used only
    # when ANTHROPIC_API_KEY is empty). OpenRouter names models "anthropic/...".
    openrouter_api_key: str = ""
    openrouter_model: str = "anthropic/claude-opus-5.5"
    # Local embedding model files (downloaded on first use, ~130 MB).
    embedding_cache_dir: Path = Path(__file__).resolve().parents[3] / "models" / "fastembed"
    # "hash" is a deterministic stand-in used by the tests only.
    embedder: Literal["fastembed", "hash"] = "fastembed"
    # Extractive mode: minimum cosine similarity to quote a document.
    kb_min_similarity: float = 0.6
    # Chat abuse / cost guard: student messages per rolling hour.
    chat_messages_per_hour: int = 40

    cors_origins: list[str] = Field(
        default_factory=lambda: ["http://localhost:3000", "http://localhost:5173"]
    )

    @property
    def jwt_issuer(self) -> str:
        return f"{self.supabase_url.rstrip('/')}/auth/v1"

    @property
    def jwks_url(self) -> str:
        return f"{self.jwt_issuer}/.well-known/jwks.json"


@lru_cache
def get_settings() -> Settings:
    return Settings()
