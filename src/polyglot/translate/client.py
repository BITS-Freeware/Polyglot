"""HTTP client for the translation endpoint.

Uses only the standard library. The endpoint is an OpenAI-style chat
completions API::

    POST {base_url}/chat/completions
    request:  {"model": ..., "messages": [{"role": ..., "content": ...}]}
    response: {"choices": [{"message": {"content": ...}}]}
"""

from __future__ import annotations

import http.client
import json
import os
import time
import urllib.error
import urllib.request
from collections.abc import Callable
from dataclasses import dataclass
from email.message import Message
from typing import Any
from urllib.parse import urlsplit

from polyglot.errors import InputError

MAX_TRIES = 5
RETRY_DELAY = 1.0  # seconds; doubles each time
MAX_DELAY = 60.0
TIMEOUT = 300.0  # seconds without a byte; a local model can be slow
# Worth another try: too many requests, and trouble that passes.
RETRY_STATUS = {408, 429, 500, 502, 503, 504, 529}


class TranslationError(RuntimeError):
    """The endpoint can't be used: it refused, or it can't be reached."""


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    """Refuse redirects, which would send the API key to another address."""

    def redirect_request(self, *args: Any) -> None:
        return None


_OPENER = urllib.request.build_opener(_NoRedirect)


@dataclass
class Client:
    """A model at an endpoint."""

    base_url: str
    model: str
    api_key: str = ""
    sleep: Callable[[float], None] = time.sleep

    def __post_init__(self) -> None:
        parts = urlsplit(self.base_url)
        if parts.scheme not in ("http", "https") or not parts.netloc:
            raise InputError(f"not an http(s) address: {self.base_url!r}")

    @classmethod
    def from_env(cls) -> Client:
        """Build a client from the ``POLYGLOT_*`` environment variables."""
        base_url = os.environ.get("POLYGLOT_BASE_URL", "").strip()
        model = os.environ.get("POLYGLOT_MODEL", "").strip()
        if not base_url or not model:
            raise InputError(
                "POLYGLOT_BASE_URL and POLYGLOT_MODEL must be set to translate"
            )
        return cls(base_url, model, os.environ.get("POLYGLOT_API_KEY", "").strip())

    @property
    def url(self) -> str:
        """The address that requests go to."""
        path = "/chat/completions"
        base = self.base_url.rstrip("/")
        return base if base.endswith(path) else base + path

    def complete(self, system: str, user: str) -> str:
        """The model's answer to a prompt."""
        messages = [
            {"role": "system", "content": system},
            {"role": "user", "content": user},
        ]
        raw = self._post({"model": self.model, "messages": messages})
        try:
            content = json.loads(raw)["choices"][0]["message"]["content"]
            if isinstance(content, list):
                content = "".join(part.get("text", "") for part in content)
        except (ValueError, LookupError, TypeError, AttributeError) as exc:
            raise TranslationError(f"not a chat completion: {_short(raw)}") from exc
        if not isinstance(content, str):
            raise TranslationError(f"the answer has no text: {_short(raw)}")
        return content

    def _post(self, body: dict[str, Any]) -> bytes:
        headers = {"Content-Type": "application/json", "User-Agent": "polyglot"}
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"
        data = json.dumps(body).encode("utf-8")
        request = urllib.request.Request(self.url, data, headers, method="POST")
        delay = RETRY_DELAY
        for attempt in range(1, MAX_TRIES + 1):
            wait = delay
            try:
                with _OPENER.open(request, timeout=TIMEOUT) as response:
                    return response.read()
            except urllib.error.HTTPError as exc:
                with exc:
                    problem = f"HTTP {exc.code}: {_short(_body(exc))}"
                if exc.code not in RETRY_STATUS or attempt == MAX_TRIES:
                    raise TranslationError(problem) from exc
                wait = max(delay, _retry_after(exc.headers))
            except (OSError, http.client.HTTPException) as exc:
                reason = getattr(exc, "reason", None) or exc
                if attempt == MAX_TRIES:
                    raise TranslationError(f"can't reach {self.url}: {reason}") from exc
            except ValueError as exc:  # a key or address that HTTP can't carry
                raise TranslationError(f"can't send the request: {exc}") from exc
            self.sleep(min(wait, MAX_DELAY))
            delay *= 2
        raise AssertionError("unreachable")


def _body(exc: urllib.error.HTTPError) -> bytes:
    try:
        return exc.read()
    except (OSError, http.client.HTTPException):
        return b""


def _retry_after(headers: Message | None) -> float:
    """The seconds that the endpoint asks to wait, if it says."""
    value = headers.get("Retry-After", "") if headers else ""
    return float(value) if value.isdecimal() else 0.0


def _short(raw: bytes) -> str:
    text = " ".join(raw.decode("utf-8", "replace").split())
    return text if len(text) <= 300 else text[:300] + "…"
