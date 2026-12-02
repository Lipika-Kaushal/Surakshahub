"""Base settings shared by every service. Values come from environment variables only."""

from __future__ import annotations

from typing import Literal

from pydantic import Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

MIN_SECRET_LENGTH = 32


class BaseServiceSettings(BaseSettings):
    model_config = SettingsConfigDict(env_file=None, extra="ignore", case_sensitive=False)

    service_name: str
    environment: Literal["development", "test", "testing", "production"] = "development"
    database_url: str | None = None
    jwt_secret: SecretStr
    jwt_algorithm: Literal["HS256"] = "HS256"
    jwt_issuer: str = "surakshahub-auth"
    access_token_ttl_minutes: int = Field(default=15, ge=1, le=60)
    event_bus: Literal["memory", "rabbitmq"] = "memory"
    rabbitmq_url: SecretStr | None = None
    log_level: str = "INFO"

    @field_validator("jwt_secret")
    @classmethod
    def _secret_strength(cls, value: SecretStr) -> SecretStr:
        if len(value.get_secret_value()) < MIN_SECRET_LENGTH:
            raise ValueError(f"JWT_SECRET must be at least {MIN_SECRET_LENGTH} characters")
        return value

    @property
    def is_production(self) -> bool:
        return self.environment == "production"
