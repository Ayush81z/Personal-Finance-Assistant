"""Thin backend-only Groq HTTP client.

Uses Groq's OpenAI-compatible REST API directly over httpx so the API key stays
strictly in backend process memory/headers and never reaches the browser. Error
messages are intentionally sanitised and never include request headers or keys.
"""

from __future__ import annotations

from typing import Any

import httpx


class GroqClientError(Exception):
    """Base class for safe, user-presentable Groq errors."""


class GroqConfigurationError(GroqClientError):
    """Raised when the Groq API key is missing."""


class GroqTimeoutError(GroqClientError):
    """Raised when Groq does not respond within the configured timeout."""


class GroqRateLimitError(GroqClientError):
    """Raised when Groq rejects a request due to rate limiting."""


class GroqConnectionError(GroqClientError):
    """Raised when Groq cannot be reached."""


class GroqAPIError(GroqClientError):
    """Raised for non-timeout, non-rate-limit Groq API errors."""

    def __init__(self, message: str, *, status_code: int | None = None) -> None:
        super().__init__(message)
        self.status_code = status_code


def _extract_safe_error_detail(response: httpx.Response) -> str:
    """Extract a short error detail without ever echoing credentials or request data."""
    try:
        payload = response.json()
    except ValueError:
        return ""
    if isinstance(payload, dict):
        error = payload.get("error")
        if isinstance(error, dict):
            msg = error.get("message")
            if isinstance(msg, str):
                return msg.strip()[:240]
        if isinstance(error, str):
            return error.strip()[:240]
        detail = payload.get("detail")
        if isinstance(detail, str):
            return detail.strip()[:240]
    return ""


class GroqClient:
    """Synchronous Groq REST client with explicit timeout and error mapping."""

    def __init__(
        self,
        *,
        api_key: str | None,
        base_url: str = "https://api.groq.com/openai/v1",
        timeout_seconds: float = 30.0,
        transport: httpx.BaseTransport | None = None,
    ) -> None:
        cleaned_key = (api_key or "").strip()
        if not cleaned_key:
            raise GroqConfigurationError("Groq API key is not configured.")
        self._api_key = cleaned_key
        self._base_url = base_url.rstrip("/")
        self._timeout = httpx.Timeout(timeout_seconds, connect=min(10.0, timeout_seconds))
        self._transport = transport

    def _headers(self) -> dict[str, str]:
        return {
            "Authorization": f"Bearer {self._api_key}",
            "Content-Type": "application/json",
            "Accept": "application/json",
        }

    def _request(
        self,
        method: str,
        path: str,
        *,
        json_body: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        url = f"{self._base_url}{path}"
        try:
            with httpx.Client(
                timeout=self._timeout,
                transport=self._transport,
                follow_redirects=False,
            ) as client:
                response = client.request(
                    method,
                    url,
                    headers=self._headers(),
                    json=json_body,
                )
        except httpx.TimeoutException as exc:
            raise GroqTimeoutError("The AI provider timed out. Please try again.") from exc
        except httpx.RequestError as exc:
            raise GroqConnectionError("Unable to reach the AI provider. Please try again.") from exc

        if response.status_code == 429:
            raise GroqRateLimitError(
                "The AI provider rate limit was reached. Please wait and try again."
            )
        if response.status_code in {401, 403}:
            raise GroqAPIError(
                "The AI provider rejected the backend credentials. Check GROQ_API_KEY.",
                status_code=response.status_code,
            )
        if response.status_code >= 400:
            detail = _extract_safe_error_detail(response)
            message = "The AI provider returned an error."
            if detail:
                message = f"The AI provider returned an error: {detail}"
            raise GroqAPIError(message, status_code=response.status_code)

        try:
            data = response.json()
        except ValueError as exc:
            raise GroqAPIError("The AI provider returned an invalid response.") from exc
        if not isinstance(data, dict):
            raise GroqAPIError("The AI provider returned an unexpected response.")
        return data

    def list_models(self) -> list[dict[str, Any]]:
        payload = self._request("GET", "/models")
        entries = payload.get("data", [])
        if not isinstance(entries, list):
            return []
        return [entry for entry in entries if isinstance(entry, dict)]

    def chat_completion(
        self,
        *,
        model: str,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]] | None = None,
        tool_choice: str | dict[str, Any] | None = None,
        max_tokens: int = 1200,
        temperature: float = 0.2,
    ) -> dict[str, Any]:
        body: dict[str, Any] = {
            "model": model,
            "messages": messages,
            "max_tokens": max_tokens,
            "temperature": temperature,
        }
        if tools:
            body["tools"] = tools
            body["tool_choice"] = tool_choice or "auto"
        return self._request("POST", "/chat/completions", json_body=body)
