"""Small typed HTTP client for the Eco-Loop FastAPI backend."""

from typing import Any

import httpx


class APIClientError(RuntimeError):
    """Raised when the dashboard cannot obtain a valid API response."""


class EcoLoopAPIClient:
    """HTTP client that keeps Streamlit separate from backend implementation details."""

    def __init__(self, base_url: str, timeout_seconds: float = 5.0) -> None:
        self._base_url = base_url.rstrip("/")
        self._timeout = timeout_seconds

    def _request(self, method: str, path: str, **kwargs: Any) -> Any:
        try:
            response = httpx.request(
                method,
                f"{self._base_url}{path}",
                timeout=self._timeout,
                **kwargs,
            )
            response.raise_for_status()
            return response.json()
        except (httpx.HTTPError, ValueError) as error:
            raise APIClientError(f"API request to {path} failed: {error}") from error

    def start(self) -> dict[str, Any]:
        return self._request("POST", "/start")

    def stop(self) -> dict[str, Any]:
        return self._request("POST", "/stop")

    def status(self) -> dict[str, Any]:
        return self._request("GET", "/status")

    def dashboard_data(self) -> dict[str, Any]:
        return self._request("GET", "/dashboard-data")

    def control(self, payload: dict[str, Any]) -> dict[str, Any]:
        return self._request("POST", "/control", json=payload)

    def run_agent_cycle(self) -> dict[str, Any]:
        return self._request("POST", "/agent/run")
