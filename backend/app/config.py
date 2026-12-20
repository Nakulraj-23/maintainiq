"""Application settings, read from environment variables or a .env file.

Every value has a safe default so the app starts on a fresh laptop. Secrets
(API keys, JWT secret) are never committed: they live in backend/.env, which
is git-ignored. See .env.example for the full list.
"""
from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parent.parent
REPO_DIR = BACKEND_DIR.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=BACKEND_DIR / ".env", extra="ignore")

    # --- database -----------------------------------------------------------
    database_url: str = "postgresql+psycopg://maintainiq:maintainiq@localhost:5432/maintainiq"

    # --- auth ---------------------------------------------------------------
    jwt_secret: str = "change-me-in-backend-env"
    jwt_minutes: int = 8 * 60

    # --- data ---------------------------------------------------------------
    # Path to the real MetroPT-3 CSV. When it is missing, the labelled
    # synthetic fixture is used instead and the UI says so.
    metropt_csv: Path = REPO_DIR / "data" / "MetroPT3(AirCompressor).csv"
    fixture_csv: Path = REPO_DIR / "data" / "fixture_metropt_like.csv"

    # --- language models ----------------------------------------------------
    # Comma-separated order in which providers are tried. Providers without a
    # key are skipped. "offline" is a deterministic composer that needs no
    # network; it is always last so the demo never dies.
    llm_providers: str = "groq,gemini,ollama,offline"
    llm_mode: str = "live"  # live | record | replay
    groq_api_key: str = ""
    groq_model: str = "openai/gpt-oss-120b"
    gemini_api_key: str = ""
    gemini_model: str = "gemini-2.5-flash"
    ollama_url: str = "http://localhost:11434"
    ollama_model: str = "qwen3:4b"
    llm_timeout_s: float = 45.0

    # --- retrieval ----------------------------------------------------------
    # "fastembed" downloads BAAI/bge-small-en-v1.5 (~130 MB) on first use.
    # "hashing" needs no download and is used in tests and offline.
    embedder: str = "fastembed"
    embed_dim: int = 384
    retrieval_k: int = 4

    # --- watcher ------------------------------------------------------------
    window_minutes: int = 60
    alert_consecutive_windows: int = 2


@lru_cache
def get_settings() -> Settings:
    return Settings()
