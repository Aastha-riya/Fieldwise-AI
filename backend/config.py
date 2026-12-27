"""
Application configuration loaded from environment variables via pydantic-settings.
All secrets (API keys, etc.) must be set in environment variables or a .env file —
never hard-coded in source.
"""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Optional

from pydantic_settings import BaseSettings, SettingsConfigDict

_PROJECT_ROOT = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    """Central settings object.  Values are read from the environment (or a
    .env file in the project root) at first access and cached thereafter."""

    model_config = SettingsConfigDict(
        env_file=str(_PROJECT_ROOT / ".env"),
        env_file_encoding="utf-8",
        case_sensitive=True,
        extra="ignore",
    )

    # ------------------------------------------------------------------ #
    # Environment / server
    # ------------------------------------------------------------------ #
    ENV: str = "development"
    ENABLE_DOCS: bool = True
    CORS_ORIGINS: str = (
        "http://localhost:5173,http://127.0.0.1:5173,"
        "http://localhost:8000,http://127.0.0.1:8000"
    )
    FRONTEND_DIST_DIR: Optional[str] = None

    # ------------------------------------------------------------------ #
    # Database
    # ------------------------------------------------------------------ #
    DATABASE_URL: str = f"sqlite+aiosqlite:///{(_PROJECT_ROOT / 'fieldwise.db').as_posix()}"

    # ------------------------------------------------------------------ #
    # Task Pack
    # ------------------------------------------------------------------ #
    TASK_PACK_PATH: Optional[str] = None

    # ------------------------------------------------------------------ #
    # File storage
    # ------------------------------------------------------------------ #
    UPLOAD_BASE_DIR: str = "./uploads"

    # ------------------------------------------------------------------ #
    # Image quality
    # ------------------------------------------------------------------ #
    BLUR_THRESHOLD: float = 100.0

    # ------------------------------------------------------------------ #
    # Groq LLM / Vision
    # ------------------------------------------------------------------ #
    GROQ_API_KEY: str = ""
    GROQ_TEXT_MODEL: str = "llama-3.1-8b-instant"
    GROQ_VISION_MODEL: str = "qwen/qwen3.8-27b"

    # ------------------------------------------------------------------ #
    # Upload size limits
    # ------------------------------------------------------------------ #
    MAX_IMAGE_SIZE_MB: int = 20
    MAX_DOC_SIZE_MB: int = 50

    @property
    def cors_origins_list(self) -> list[str]:
        """Parse comma-separated CORS_ORIGINS into a clean list."""
        origins = [o.strip() for o in self.CORS_ORIGINS.split(",") if o.strip()]
        return origins or ["http://localhost:5173"]

    @property
    def resolved_frontend_dist(self) -> Optional[Path]:
        """Return the built frontend dist directory if it exists."""
        if self.FRONTEND_DIST_DIR:
            candidate = Path(self.FRONTEND_DIST_DIR).resolve()
        else:
            candidate = (_PROJECT_ROOT / "frontend" / "dist").resolve()
        if candidate.is_dir() and (candidate / "index.html").is_file():
            return candidate
        return None


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return the singleton Settings instance.

    Using ``@lru_cache`` means the .env file is read exactly once per
    process lifetime.  Call ``get_settings.cache_clear()`` in tests to
    reload settings between test cases.
    """
    return Settings()
