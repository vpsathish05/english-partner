"""Configuration, loaded from .env via pydantic-settings.

Every value that could differ between machines lives here. Nothing reads
os.environ directly.
"""

from datetime import date
from functools import lru_cache
from typing import Literal

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env", env_file_encoding="utf-8", extra="ignore"
    )

    # ---- Telegram ------------------------------------------------------
    telegram_bot_token: str
    telegram_allowed_chat_id: int
    """The security boundary. See app/bot/middleware.py and docs/07-security.md."""

    # ---- Database ------------------------------------------------------
    database_url: str
    """SQLAlchemy async connection string. For local PG: postgresql+asyncpg://user:pass@localhost/db"""

    # ---- LLM -----------------------------------------------------------
    llm_provider: Literal["ollama", "openai", "anthropic"] = "ollama"
    ollama_base_url: str = "http://localhost:11434/v1"
    ollama_model: str = "qwen3.5:9b"
    llm_api_key: str | None = None

    # ---- Speech --------------------------------------------------------
    whisper_model: Literal["tiny", "base", "small", "medium", "large-v3"] = "medium"
    whisper_compute_type: Literal["int8", "float16", "float32"] = "int8"
    whisper_device: Literal["cuda", "cpu"] = "cuda"
    retain_audio: bool = False

    # ---- Plan ----------------------------------------------------------
    timezone: str = "Asia/Kolkata"
    plan_start_date: date = date(2026, 8, 5)
    hours_target: int = 115

    # ---- Server --------------------------------------------------------
    host: str = "127.0.0.1"
    port: int = 8000
    log_level: str = "INFO"

    @field_validator("whisper_model")
    @classmethod
    def _guard_vram(cls, v: str, info) -> str:
        """large-v3 in float16 is ~4.5GB and will OOM alongside an 8B model.

        See docs/05-voice-pipeline.md for the full 8GB budget.
        """
        if v == "large-v3" and info.data.get("whisper_compute_type") == "float16":
            raise ValueError(
                "whisper_model=large-v3 with float16 exceeds the 8GB VRAM budget "
                "when Ollama holds an 8B model. Use medium/int8, or small/int8."
            )
        return v

    @field_validator("host")
    @classmethod
    def _warn_on_public_bind(cls, v: str) -> str:
        """The dashboard has no authentication."""
        if v == "0.0.0.0":  # noqa: S104
            raise ValueError(
                "Refusing to bind 0.0.0.0: the dashboard is unauthenticated and would "
                "be readable by anyone on the network. Use 127.0.0.1 and an SSH tunnel "
                "if remote access is needed."
            )
        return v

    @property
    def alembic_url(self) -> str:
        """Used by migrations/env.py. Same as database_url for local PG."""
        return self.database_url


@lru_cache
def get_settings() -> Settings:
    return Settings()  # type: ignore[call-arg]
