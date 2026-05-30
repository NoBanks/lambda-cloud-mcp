"""Lambda Labs Cloud API client."""

import base64
import os
from typing import Any

import httpx

LAMBDA_API_BASE_DEFAULT = "https://cloud.lambdalabs.com/api/v1"
LAMBDA_API_KEY_ENV = "LAMBDA_CLOUD_API_KEY"
LAMBDA_API_BASE_ENV = "LAMBDA_CLOUD_API_BASE"
LAMBDA_ALLOW_LAUNCH_ENV = "LAMBDA_ALLOW_LAUNCH"
LAMBDA_ALLOW_TERMINATE_ENV = "LAMBDA_ALLOW_TERMINATE"


class LambdaAPIError(Exception):
    """Raised when the Lambda Cloud API returns an error."""

    def __init__(self, message: str, status_code: int | None = None, response_body: dict[str, Any] | None = None):
        super().__init__(message)
        self.message = message
        self.status_code = status_code
        self.response_body = response_body


class LambdaClient:
    """Async client for Lambda Labs Cloud REST API.

    Auth is Bearer token. The Lambda Cloud API key is generated in the
    operator's Lambda dashboard and passed via LAMBDA_CLOUD_API_KEY env var.
    """

    def __init__(self):
        api_key = os.environ.get(LAMBDA_API_KEY_ENV)
        if not api_key:
            raise ValueError("LAMBDA_CLOUD_API_KEY environment variable is required")
        self._api_key = api_key
        self._base_url = os.environ.get(LAMBDA_API_BASE_ENV, LAMBDA_API_BASE_DEFAULT)
        self._launch_enabled = os.environ.get(LAMBDA_ALLOW_LAUNCH_ENV, "false").lower() == "true"
        self._terminate_enabled = os.environ.get(LAMBDA_ALLOW_TERMINATE_ENV, "false").lower() == "true"
        self._client: httpx.AsyncClient | None = None

    @property
    def launch_enabled(self) -> bool:
        return self._launch_enabled

    @property
    def terminate_enabled(self) -> bool:
        return self._terminate_enabled

    def _headers(self) -> dict[str, str]:
        return {
            "Authorization": f"Bearer {self._api_key}",
            "Content-Type": "application/json",
            "Accept": "application/json",
        }

    async def _get_http(self) -> httpx.AsyncClient:
        if self._client is None:
            self._client = httpx.AsyncClient(
                base_url=self._base_url,
                headers=self._headers(),
                timeout=httpx.Timeout(45.0, connect=10.0),
            )
        return self._client

    async def close(self) -> None:
        if self._client is not None:
            await self._client.aclose()
            self._client = None

    def _handle_response(self, response: httpx.Response) -> dict[str, Any]:
        try:
            body = response.json() if response.content else {"success": True}
        except Exception:
            body = {"raw": response.text}

        if response.status_code >= 400:
            if response.status_code == 429:
                retry_after = response.headers.get("Retry-After", "30")
                try:
                    retry_seconds = int(retry_after)
                except ValueError:
                    retry_seconds = 30
                return {"error": "rate_limited", "retry_after_seconds": retry_seconds}
            raise LambdaAPIError(
                message=f"Lambda Cloud API error: {response.status_code}",
                status_code=response.status_code,
                response_body=body,
            )
        return body

    async def get(self, path: str, params: dict[str, Any] | None = None) -> dict[str, Any]:
        client = await self._get_http()
        response = await client.get(path, params=params)
        return self._handle_response(response)

    async def post(self, path: str, body: dict[str, Any]) -> dict[str, Any]:
        client = await self._get_http()
        response = await client.post(path, json=body)
        return self._handle_response(response)
