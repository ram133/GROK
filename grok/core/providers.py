"""Text-generation providers for GROK."""

from __future__ import annotations

import os
from typing import Any

import httpx


class ProviderError(RuntimeError):
    """A provider could not return a usable response."""


class XAIProvider:
    """Minimal client for xAI's Responses API (no SDK or extra dependency)."""

    DEFAULT_BASE_URL = "https://api.x.ai/v1"
    DEFAULT_MODEL = "grok-4.7"
    SYSTEM_PROMPT = (
        "You are Grok, a helpful AI assistant. Complete the user's task directly, "
        "clearly, and accurately. Do not claim to have browsed the web, used tools, "
        "or verified current facts unless that capability was actually provided. "
        "Use Markdown when it improves readability."
    )

    def __init__(
        self,
        api_key: str | None = None,
        model: str | None = None,
        base_url: str | None = None,
        timeout: float = 90.0,
    ) -> None:
        self.api_key = api_key if api_key is not None else os.getenv("XAI_API_KEY")
        self.model = model or os.getenv("XAI_MODEL") or self.DEFAULT_MODEL
        self.base_url = (
            base_url or os.getenv("XAI_BASE_URL") or self.DEFAULT_BASE_URL
        ).rstrip("/")
        self.timeout = timeout

    def generate(self, task: str) -> str:
        """Send a single prompt and return the assistant's response text."""
        if not self.api_key:
            raise ProviderError(
                "Live Grok needs an xAI API key. Set XAI_API_KEY in your shell, "
                "then try again. The xAI API requires an account with credits."
            )

        request_body = {
            "model": self.model,
            "store": False,
            "input": [
                {"role": "system", "content": self.SYSTEM_PROMPT},
                {"role": "user", "content": task},
            ],
        }
        try:
            response = httpx.post(
                f"{self.base_url}/responses",
                headers={
                    "Authorization": f"Bearer {self.api_key}",
                    "Content-Type": "application/json",
                },
                json=request_body,
                timeout=self.timeout,
            )
            response.raise_for_status()
        except httpx.HTTPStatusError as exc:
            detail = self._error_detail(exc.response)
            status = exc.response.status_code
            if status in (401, 403):
                raise ProviderError(
                    "xAI rejected the API key or model access. Check XAI_API_KEY "
                    "and the model permissions in your xAI account."
                ) from exc
            if status == 402:
                raise ProviderError(
                    "xAI reports that the account needs credits or billing setup. "
                    "Check the xAI console before retrying."
                ) from exc
            suffix = f": {detail}" if detail else ""
            raise ProviderError(f"xAI API returned HTTP {status}{suffix}") from exc
        except httpx.TimeoutException as exc:
            raise ProviderError(
                f"The xAI request timed out after {self.timeout:g} seconds."
            ) from exc
        except httpx.HTTPError as exc:
            raise ProviderError(f"Could not connect to the xAI API: {exc}") from exc

        try:
            payload = response.json()
        except (ValueError, AttributeError) as exc:
            raise ProviderError("xAI returned a response that was not valid JSON.") from exc
        if not isinstance(payload, dict):
            raise ProviderError("xAI returned an unexpected response format.")

        output_text = self._extract_text(payload)
        if not output_text:
            status = payload.get("status")
            detail = self._error_detail_from_payload(payload)
            if status and status != "completed":
                raise ProviderError(
                    f"xAI response did not complete (status: {status})."
                    + (f" {detail}" if detail else "")
                )
            raise ProviderError("xAI returned no text in its response.")
        return output_text

    @staticmethod
    def _extract_text(payload: dict[str, Any]) -> str:
        """Handle the documented Responses API output and its text shortcut."""
        shortcut = payload.get("output_text")
        if isinstance(shortcut, str) and shortcut.strip():
            return shortcut.strip()

        chunks: list[str] = []
        output = payload.get("output", [])
        if not isinstance(output, list):
            return ""
        for item in output:
            if not isinstance(item, dict):
                continue
            content = item.get("content", [])
            if not isinstance(content, list):
                continue
            for part in content:
                if not isinstance(part, dict):
                    continue
                text = part.get("text")
                if not isinstance(text, str):
                    text = part.get("refusal")
                if isinstance(text, str) and text.strip():
                    chunks.append(text.strip())
        return "\n".join(chunks)

    @classmethod
    def _error_detail(cls, response: Any) -> str:
        try:
            payload = response.json()
        except (ValueError, AttributeError):
            return ""
        if isinstance(payload, dict):
            return cls._error_detail_from_payload(payload)
        return ""

    @staticmethod
    def _error_detail_from_payload(payload: dict[str, Any]) -> str:
        error = payload.get("error")
        if isinstance(error, dict):
            message = error.get("message")
            if isinstance(message, str):
                return message.strip()
        if isinstance(error, str):
            return error.strip()
        message = payload.get("message")
        return message.strip() if isinstance(message, str) else ""

class OllamaProvider:
    """Client for a local Ollama server; this is not xAI Grok."""

    DEFAULT_BASE_URL = "http://localhost:11434"
    DEFAULT_MODEL = "llama3.2"
    SYSTEM_PROMPT = (
        "You are a helpful local AI assistant. Complete the user's task directly, "
        "clearly, and accurately. Do not claim to have browsed the web, used tools, "
        "or verified current facts unless that capability was actually provided. "
        "Use Markdown when it improves readability."
    )

    def __init__(
        self,
        model: str | None = None,
        base_url: str | None = None,
        timeout: float = 120.0,
    ) -> None:
        self.model = model or os.getenv("OLLAMA_MODEL") or self.DEFAULT_MODEL
        self.base_url = (
            base_url or os.getenv("OLLAMA_BASE_URL") or self.DEFAULT_BASE_URL
        ).rstrip("/")
        self.timeout = timeout

    def generate(self, task: str) -> str:
        """Send a single prompt to the configured Ollama server."""
        request_body = {
            "model": self.model,
            "stream": False,
            "messages": [
                {"role": "system", "content": self.SYSTEM_PROMPT},
                {"role": "user", "content": task},
            ],
        }
        try:
            response = httpx.post(
                f"{self.base_url}/api/chat",
                json=request_body,
                timeout=self.timeout,
            )
            response.raise_for_status()
        except httpx.HTTPStatusError as exc:
            detail = XAIProvider._error_detail(exc.response)
            status = exc.response.status_code
            if status == 404:
                raise ProviderError(
                    f"Ollama could not find model '{self.model}'. Run "
                    f"'ollama pull {self.model}' and try again."
                ) from exc
            suffix = f": {detail}" if detail else ""
            raise ProviderError(f"Ollama returned HTTP {status}{suffix}") from exc
        except httpx.TimeoutException as exc:
            raise ProviderError(
                f"The Ollama request timed out after {self.timeout:g} seconds."
            ) from exc
        except httpx.HTTPError as exc:
            raise ProviderError(
                f"Could not connect to Ollama at {self.base_url}. Make sure the "
                f"Ollama app/server is running and the model '{self.model}' is installed. "
                f"Details: {exc}"
            ) from exc

        try:
            payload = response.json()
        except (ValueError, AttributeError) as exc:
            raise ProviderError("Ollama returned a response that was not valid JSON.") from exc
        if not isinstance(payload, dict):
            raise ProviderError("Ollama returned an unexpected response format.")
        message = payload.get("message")
        content = message.get("content") if isinstance(message, dict) else None
        if not isinstance(content, str) or not content.strip():
            raise ProviderError("Ollama returned no text in its response.")
        return content.strip()

