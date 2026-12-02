from __future__ import annotations

from suraksha_common.config import BaseServiceSettings


class Settings(BaseServiceSettings):
    service_name: str = "payment-service"
    policy_url: str = "http://policy-service:8005"
    payment_allow_simulated_failure: bool = False
