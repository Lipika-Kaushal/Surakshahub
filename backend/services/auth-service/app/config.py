from __future__ import annotations

from pydantic import EmailStr, Field, SecretStr
from pydantic_settings import SettingsConfigDict

from suraksha_common.config import BaseServiceSettings


class Settings(BaseServiceSettings):
    model_config = SettingsConfigDict(env_ignore_empty=True)

    service_name: str = "auth-service"
    refresh_token_ttl_days: int = Field(default=7, ge=1, le=30)
    bcrypt_rounds: int = Field(default=12, ge=4, le=15)
    admin_bootstrap_email: EmailStr | None = None
    admin_bootstrap_password: SecretStr | None = None
    demo_bootstrap_email: EmailStr | None = None
    demo_bootstrap_password: SecretStr | None = None
