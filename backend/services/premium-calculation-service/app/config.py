from __future__ import annotations

from pydantic import Field

from suraksha_common.config import BaseServiceSettings


class Settings(BaseServiceSettings):
    service_name: str = "premium-calculation-service"
    catalog_url: str = "http://catalog-service:8003"
    quote_validity_days: int = Field(default=30, ge=1, le=90)
