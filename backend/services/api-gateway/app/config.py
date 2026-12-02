from __future__ import annotations

from pydantic import Field

from suraksha_common.config import BaseServiceSettings


class Settings(BaseServiceSettings):
    service_name: str = "api-gateway"
    auth_url: str = "http://auth-service:8001"
    customer_url: str = "http://customer-service:8002"
    catalog_url: str = "http://catalog-service:8003"
    calculation_url: str = "http://premium-calculation-service:8004"
    policy_url: str = "http://policy-service:8005"
    payment_url: str = "http://payment-service:8006"
    notification_url: str = "http://notification-service:8007"
    admin_url: str = "http://admin-service:8008"
    assistant_url: str = "http://assistant-service:8009"
    cors_origins: list[str] = Field(default_factory=lambda: ["http://localhost:5173"])
    rate_limit_per_minute: int = Field(default=120, ge=1)
    auth_rate_limit_per_minute: int = Field(default=10, ge=1)
    trust_forwarded_for: bool = False
    upstream_timeout_seconds: float = Field(default=10.0, gt=0, le=60)
    max_body_bytes: int = Field(default=1_048_576, ge=1024)

    def routes(self) -> dict[str, str]:
        """Gateway prefix (first segment after /api/v1/) -> upstream base URL."""
        return {
            "auth": self.auth_url,
            "customers": self.customer_url,
            "catalog": self.catalog_url,
            "quotes": self.calculation_url,
            "policies": self.policy_url,
            "payments": self.payment_url,
            "notifications": self.notification_url,
            "admin": self.admin_url,
            "assistant": self.assistant_url,
        }
