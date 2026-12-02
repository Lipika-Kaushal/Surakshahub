"""Outbound service-to-service HTTP client with timeout, retries and a circuit breaker."""

from __future__ import annotations

import logging
import threading
import time
from typing import Any

import httpx

from suraksha_common.config import BaseServiceSettings
from suraksha_common.errors import UpstreamUnavailableError
from suraksha_common.logging import correlation_id_var
from suraksha_common.security import mint_service_token

logger = logging.getLogger(__name__)


class CircuitBreaker:
    def __init__(self, failure_threshold: int = 5, reset_timeout: float = 30.0) -> None:
        self.failure_threshold = failure_threshold
        self.reset_timeout = reset_timeout
        self._failures = 0
        self._opened_at: float | None = None
        self._lock = threading.Lock()

    def allow(self) -> bool:
        with self._lock:
            if self._opened_at is None:
                return True
            # half-open after the timeout: let a call through
            return time.monotonic() - self._opened_at >= self.reset_timeout

    def record_success(self) -> None:
        with self._lock:
            self._failures = 0
            self._opened_at = None

    def record_failure(self) -> None:
        with self._lock:
            self._failures += 1
            if self._failures >= self.failure_threshold:
                self._opened_at = time.monotonic()


class ServiceClient:
    def __init__(
        self,
        *,
        base_url: str,
        settings: BaseServiceSettings,
        timeout: float = 3.0,
        retries: int = 2,
        transport: httpx.BaseTransport | None = None,
        breaker: CircuitBreaker | None = None,
    ) -> None:
        self.settings = settings
        self.retries = retries
        self.breaker = breaker or CircuitBreaker()
        self._client = httpx.Client(base_url=base_url, timeout=timeout, transport=transport)

    def _headers(self) -> dict[str, str]:
        token = mint_service_token(
            self.settings.service_name,
            self.settings.jwt_secret.get_secret_value(),
            self.settings.jwt_issuer,
        )
        headers = {"Authorization": f"Bearer {token}"}
        cid = correlation_id_var.get()
        if cid:
            headers["X-Correlation-ID"] = cid
        return headers

    def get_json(self, path: str) -> dict[str, Any] | None:
        """GET with retries. Returns None on 404; raises UpstreamUnavailableError otherwise."""
        if not self.breaker.allow():
            raise UpstreamUnavailableError("Circuit open for upstream service")
        last_error: Exception | None = None
        for attempt in range(self.retries + 1):
            try:
                response = self._client.get(path, headers=self._headers())
                if response.status_code == 404:
                    self.breaker.record_success()
                    return None
                if response.status_code >= 500:
                    raise httpx.HTTPStatusError(
                        "upstream 5xx", request=response.request, response=response
                    )
                response.raise_for_status()
                self.breaker.record_success()
                data: dict[str, Any] = response.json()
                return data
            except (httpx.TransportError, httpx.HTTPStatusError) as exc:
                last_error = exc
                status = getattr(getattr(exc, "response", None), "status_code", None)
                if status is not None and status < 500:
                    break  # 4xx other than 404: not retryable
                time.sleep(0.1 * (2**attempt))
        self.breaker.record_failure()
        logger.warning("upstream call failed", extra={"path": path, "error": str(last_error)})
        raise UpstreamUnavailableError()

    def post_json(self, path: str, payload: dict[str, Any]) -> tuple[int, dict[str, Any]]:
        """POST exactly once (never retried: POSTs are not idempotent).

        Returns ``(status_code, body)`` for 2xx and 4xx responses so callers can map
        business-rule rejections; raises UpstreamUnavailableError on 5xx, transport errors
        or an open circuit."""
        if not self.breaker.allow():
            raise UpstreamUnavailableError("Circuit open for upstream service")
        try:
            response = self._client.post(path, json=payload, headers=self._headers())
        except httpx.TransportError as exc:
            self.breaker.record_failure()
            logger.warning("upstream call failed", extra={"path": path, "error": str(exc)})
            raise UpstreamUnavailableError() from exc
        if response.status_code >= 500:
            self.breaker.record_failure()
            logger.warning("upstream 5xx", extra={"path": path, "status": response.status_code})
            raise UpstreamUnavailableError()
        self.breaker.record_success()
        try:
            body = response.json()
        except ValueError:
            body = {}
        return response.status_code, body if isinstance(body, dict) else {}

    def close(self) -> None:
        self._client.close()
