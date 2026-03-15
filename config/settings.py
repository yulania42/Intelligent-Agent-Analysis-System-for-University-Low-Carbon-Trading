"""Global configuration loaded from environment variables."""

from __future__ import annotations

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # API
    anthropic_api_key: str = Field(..., alias="ANTHROPIC_API_KEY")
    claude_model: str = Field("claude-sonnet-4-6", alias="CLAUDE_MODEL")

    # Agent behaviour
    batch_size: int = Field(5, alias="BATCH_SIZE", ge=1, le=20)
    max_retries: int = Field(3, alias="MAX_RETRIES", ge=1, le=10)
    temperature: float = Field(0.1, alias="TEMPERATURE", ge=0.0, le=1.0)
    max_tokens: int = Field(4096, alias="MAX_TOKENS", ge=256, le=8192)

    # Extraction thresholds
    min_valid_score: float = Field(0.7, alias="MIN_VALID_SCORE", ge=0.0, le=1.0)
    # Questionnaires with score between border_low and min_valid_score go to AI review
    border_low: float = Field(0.5, alias="BORDER_LOW", ge=0.0, le=1.0)

    # Timeouts
    request_timeout: int = Field(60, alias="REQUEST_TIMEOUT", ge=10, le=300)


# Module-level singleton — import `settings` everywhere
settings = Settings()  # type: ignore[call-arg]
