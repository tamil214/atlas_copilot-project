"""Environment-driven configuration for the ingestion pipeline.

All settings come from environment variables prefixed with ``ATLAS_``
(or a local ``.env`` file, which is gitignored). Secrets are held as
``SecretStr`` so they never leak into logs or reprs.
"""

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Runtime configuration for Atlas Copilot."""

    model_config = SettingsConfigDict(
        env_prefix="ATLAS_",
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # REST source
    rest_base_url: str = "https://api.example.com"
    rest_api_key: SecretStr | None = None
    rest_timeout_seconds: float = Field(default=10.0, gt=0)
    rest_max_retries: int = Field(default=3, ge=0)
    rest_backoff_base_seconds: float = Field(default=0.5, ge=0)
    rest_page_size: int = Field(default=100, ge=1, le=1000)
