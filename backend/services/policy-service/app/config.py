from __future__ import annotations

from suraksha_common.config import BaseServiceSettings


class Settings(BaseServiceSettings):
    service_name: str = "policy-service"
    catalog_url: str = "http://catalog-service:8003"
    calculation_url: str = "http://premium-calculation-service:8004"
