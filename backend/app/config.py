"""Central configuration. Everything is read from environment variables."""
import os
from dataclasses import dataclass


def _bool(name: str, default: bool) -> bool:
    return os.getenv(name, str(default)).strip().lower() in {"1", "true", "yes", "on"}


@dataclass(frozen=True)
class Settings:
    # --- core ---
    database_url: str = os.getenv(
        "DATABASE_URL", "postgresql+psycopg2://ops:ops@localhost:5432/opscrew"
    )
    secret_key: str = os.getenv("SECRET_KEY", "dev-secret-change-me")
    access_token_minutes: int = int(os.getenv("ACCESS_TOKEN_MINUTES", "720"))
    cors_origins: str = os.getenv("CORS_ORIGINS", "http://localhost:5173,http://localhost:8080")

    # --- LLM ---
    # Leave OPENAI_API_KEY empty to run in deterministic "demo mode" (no external calls).
    openai_api_key: str = os.getenv("OPENAI_API_KEY", "")
    openai_model: str = os.getenv("OPENAI_MODEL", "gpt-4o-mini")

    # --- task execution ---
    # thread  : run tasks in a background thread pool inside the API process (simplest)
    # celery  : send tasks to Celery workers via Redis (used by docker-compose)
    # inline  : run synchronously inside the request (tests only)
    task_runner: str = os.getenv("TASK_RUNNER", "thread")
    redis_url: str = os.getenv("REDIS_URL", "redis://localhost:6379/0")
    thread_workers: int = int(os.getenv("THREAD_WORKERS", "4"))

    # --- human approval + quality gate ---
    approval_timeout_seconds: int = int(os.getenv("APPROVAL_TIMEOUT_SECONDS", "1800"))
    approval_poll_seconds: float = float(os.getenv("APPROVAL_POLL_SECONDS", "2"))
    quality_threshold: float = float(os.getenv("QUALITY_THRESHOLD", "7"))
    max_report_retries: int = int(os.getenv("MAX_REPORT_RETRIES", "1"))

    # --- vector store (ChromaDB) ---
    vector_store_enabled: bool = _bool("VECTOR_STORE_ENABLED", True)
    chroma_host: str = os.getenv("CHROMA_HOST", "")  # empty -> embedded persistent client
    chroma_port: int = int(os.getenv("CHROMA_PORT", "8000"))
    chroma_path: str = os.getenv("CHROMA_PATH", "./chroma_data")

    # --- misc ---
    seed_demo_data: bool = _bool("SEED_DEMO_DATA", True)
    smtp_host: str = os.getenv("SMTP_HOST", "")
    smtp_port: int = int(os.getenv("SMTP_PORT", "587"))
    smtp_user: str = os.getenv("SMTP_USER", "")
    smtp_password: str = os.getenv("SMTP_PASSWORD", "")
    smtp_from: str = os.getenv("SMTP_FROM", "ops-crew@localhost")


settings = Settings()
