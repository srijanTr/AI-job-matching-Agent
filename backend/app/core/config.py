"""Application configuration.

All secrets and environment-specific values are read from environment
variables (via a root ``.env`` file).  Nothing is hard-coded.
"""
from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path

from dotenv import load_dotenv

# Project root is three levels up from this file: backend/app/core/config.py
PROJECT_ROOT = Path(__file__).resolve().parents[3]

# Load .env from project root first, then backend/.env for local overrides.
# Tests set SKIP_DOTENV=1 so a developer's .env can never point the test suite
# at the real database or a paid LLM.
if os.getenv("SKIP_DOTENV") != "1":
    load_dotenv(PROJECT_ROOT / ".env")
    load_dotenv(PROJECT_ROOT / "backend" / ".env", override=True)


DEV_SECRET_KEY = "dev-only-insecure-key-never-use-this-in-production"


class Settings:
    """Central, environment-driven settings object."""

    def __init__(self) -> None:
        # Vercel sets VERCEL=1. Anything hosted there is treated as production.
        self.on_vercel: bool = bool(os.getenv("VERCEL"))
        self.env: str = "production" if self.on_vercel else os.getenv("ENV", "development")
        self.secret_key: str = os.getenv("SECRET_KEY", "").strip() or DEV_SECRET_KEY
        if self.env == "production" and self.secret_key == DEV_SECRET_KEY:
            raise RuntimeError("Set SECRET_KEY to a long random string in production.")
        if self.env == "production" and len(self.secret_key) < 32:
            raise RuntimeError("SECRET_KEY must be at least 32 characters in production.")
        self.jwt_algorithm: str = "HS256"
        self.access_token_expire_minutes: int = int(
            os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", "1440")
        )

        # SQLite is the zero-setup default; PostgreSQL is fully supported
        # through the same SQLAlchemy models (see docker-compose.yml).
        self.database_url: str = os.getenv(
            "DATABASE_URL", "sqlite:///./jobagent.db"
        )
        # Hosted Postgres gives postgres:// or postgresql:// URLs; name the
        # installed driver, since SQLAlchemy 2.1 would otherwise pick psycopg 3.
        for prefix in ("postgres://", "postgresql://"):
            if self.database_url.startswith(prefix):
                self.database_url = "postgresql+psycopg2://" + self.database_url[len(prefix):]
        if self.on_vercel and self.database_url.startswith("sqlite"):
            raise RuntimeError("Set DATABASE_URL to a Postgres database; SQLite is lost on Vercel.")

        self.cors_origins: list[str] = [
            o.strip()
            for o in os.getenv(
                "CORS_ORIGINS",
                "" if self.env == "production" else "http://localhost:5173,http://localhost:4173",
            ).split(",")
            if o.strip()
        ]

        # Vercel rejects request bodies over 4.5 MB.
        self.max_upload_mb: int = int(os.getenv("MAX_UPLOAD_MB", "4"))
        self.allowed_resume_extensions: tuple[str, ...] = tuple(
            e.strip().lower()
            for e in os.getenv("ALLOWED_RESUME_EXTENSIONS", ".pdf,.docx").split(",")
            if e.strip()
        )
        self.upload_dir: Path = Path(
            os.getenv("UPLOAD_DIR")
            # Only /tmp is writable on Vercel.
            or ("/tmp/uploads" if self.on_vercel else PROJECT_ROOT / "backend" / "storage" / "uploads")
        )

        # Outgoing email (password reset). Empty host => no email is sent.
        self.smtp_host: str = os.getenv("SMTP_HOST", "").strip()
        self.smtp_port: int = int(os.getenv("SMTP_PORT", "587"))
        self.smtp_user: str = os.getenv("SMTP_USER", "").strip()
        self.smtp_password: str = os.getenv("SMTP_PASSWORD", "").strip()
        self.email_from: str = os.getenv("EMAIL_FROM", "").strip() or self.smtp_user

        # Generative AI (optional).  Empty key => labeled demo/fallback mode.
        self.llm_api_key: str = os.getenv("LLM_API_KEY", "").strip()
        self.llm_base_url: str = os.getenv(
            "LLM_BASE_URL", "https://api.openai.com/v1"
        ).rstrip("/")
        self.llm_model: str = os.getenv("LLM_MODEL", "gpt-4o-mini")

        # Sentence-transformers semantic embeddings are optional; the engine
        # falls back to pure TF-IDF when unavailable or disabled.
        self.enable_sentence_transformers: bool = os.getenv(
            "ENABLE_SENTENCE_TRANSFORMERS", "false"
        ).lower() in {"1", "true", "yes"}

        # Seed admin credentials
        self.admin_email: str = os.getenv("ADMIN_EMAIL", "admin@example.com")
        self.admin_password: str = os.getenv("ADMIN_PASSWORD", "Admin@12345")

        # Matching weights (must sum to 1.0 - validated in the matcher).
        self.matching_weights: dict[str, float] = {
            "technical_skills": 0.40,
            "education": 0.15,
            "experience": 0.15,
            "projects": 0.10,
            "role_relevance": 0.10,
            "location_preferences": 0.10,
        }


    @property
    def llm_enabled(self) -> bool:
        """True when a real LLM API key is configured."""
        return bool(self.llm_api_key)


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()