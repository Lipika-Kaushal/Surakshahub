from __future__ import annotations

from suraksha_common.config import BaseServiceSettings


class Settings(BaseServiceSettings):
    service_name: str = "catalog-service"
    seed_demo_products: bool = False
