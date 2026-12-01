"""HTTP client for the translation endpoint (M4).

Uses only the standard library (``urllib``). The endpoint is an OpenAI-style
chat completions API: the client sends a JSON body and reads a JSON response.

Wire format (POST to ``base_url``):

    request:  {"model": ..., "messages": [{"role": "user", "content": ...}]}
    response: {"choices": [{"message": {"content": ...}}]}

The content is a compact JSON array of masked source strings; the model is
instructed to return a JSON array of translations in the same order.
"""

from __future__ import annotations

import json
import os
import time
import urllib.error
import urllib.request
from collections.abc import Callable
from dataclasses import dataclass, field

MAX_BATCH_STRINGS = 40
MAX_BATCH_CHARS = 6000
MAX_RETRIES = 5
RETRY_BASE_DELAY = 1.0  # seconds; doubles each retry


class TranslationError(RuntimeError):
    """The endpoint returned an error or an unparseable response."""


@dataclass
class Client:
    base_url: str
    model: str
    api_key: str
    _sleep: Callable[[float], None] | None = field(default=None, repr=False)

    def _sleep_fn(self) -> Callable[[float], None]:
        return self._sleep if self._sleep is not None else time.sleep

    @classmethod
    def from_env(cls) -> Client:
        """Build a client from POLYGLOT_BASE_URL, POLYGLOT_MODEL, POLYGLOT_API_KEY."""
        base_url = os.environ.get("POLYGLOT_BASE_URL")
        model = os.environ.get("POLYGLOT_MODEL")
        api_key = os.environ.get("POLYGLOT_API_KEY", "")
        if not base_url or not model:
            raise TranslationError(
                "POLYGLOT_BASE_URL and POLYGLOT_MODEL must be set to translate"
            )
        return cls(base_url=base_url, model=model, api_key=api_key)

    def translate_batch(
        self, source_locale: str, target_locale: str, strings: list[str]
    ) -> list[str]:
        """Translate one batch (already within size limits)."""
        prompt = _build_prompt(source_locale, target_locale, strings)
        body = {
            "model": self.model,
            "messages": [{"role": "user", "content": prompt}],
        }
        raw = self._post(body)
        return _parse_response(raw, len(strings))

    def translate(
        self,
        source_locale: str,
        target_locale: str,
        strings: list[str],
        max_count: int = MAX_BATCH_STRINGS,
        max_chars: int = MAX_BATCH_CHARS,
    ) -> list[str]:
        """Translate any number of strings, batching as needed."""
        out: list[str] = []
        for batch in batch_strings(strings, max_count, max_chars):
            out.extend(self.translate_batch(source_locale, target_locale, batch))
        return out

    def _post(self, body: dict) -> str:
        data = json.dumps(body).encode("utf-8")
        request = urllib.request.Request(
            self.base_url,
            data=data,
            headers={
                "Content-Type": "application/json",
                "Authorization": f"Bearer {self.api_key}",
            },
            method="POST",
        )
        last_error: Exception | None = None
        for attempt in range(MAX_RETRIES):
            try:
                with urllib.request.urlopen(request) as response:
                    return response.read().decode("utf-8")
            except urllib.error.HTTPError as err:
                last_error = err
                if err.code == 429 and attempt < MAX_RETRIES - 1:
                    self._sleep_fn()(RETRY_BASE_DELAY * (2**attempt))
                    continue
                detail = err.read().decode("utf-8", "replace")
                raise TranslationError(f"HTTP {err.code}: {detail}") from err
            except urllib.error.URLError as err:
                last_error = err
                if attempt < MAX_RETRIES - 1:
                    self._sleep_fn()(RETRY_BASE_DELAY * (2**attempt))
                    continue
                raise TranslationError(f"connection error: {err.reason}") from err
        raise TranslationError(f"retries exhausted: {last_error}")


def batch_strings(
    strings: list[str],
    max_count: int = MAX_BATCH_STRINGS,
    max_chars: int = MAX_BATCH_CHARS,
) -> list[list[str]]:
    """Split strings into batches of at most ``max_count`` and ``max_chars``.

    A batch is cut when adding the next string would exceed either limit.
    A single string longer than ``max_chars`` gets its own batch.
    """
    batches: list[list[str]] = []
    current: list[str] = []
    current_chars = 0
    for s in strings:
        too_many = len(current) >= max_count
        too_long = current_chars + len(s) > max_chars
        if current and (too_many or too_long):
            batches.append(current)
            current = []
            current_chars = 0
        current.append(s)
        current_chars += len(s)
    if current:
        batches.append(current)
    return batches


def _build_prompt(source_locale: str, target_locale: str, strings: list[str]) -> str:
    return (
        "Translate each string from "
        f"{source_locale} to {target_locale}. "
        "Preserve every placeholder token exactly as written. "
        "Return a JSON array of strings in the same order, nothing else.\n"
        + json.dumps(strings, ensure_ascii=False)
    )


def _parse_response(raw: str, expected: int) -> list[str]:
    try:
        payload = json.loads(raw)
    except json.JSONDecodeError as err:
        raise TranslationError(f"invalid JSON response: {err}") from err
    try:
        content = payload["choices"][0]["message"]["content"]
    except (KeyError, IndexError, TypeError) as err:
        raise TranslationError(f"unexpected response shape: {raw[:200]!r}") from err
    if isinstance(content, str):
        content = _strip_code_fence(content)
        try:
            values = json.loads(content)
        except json.JSONDecodeError as err:
            raise TranslationError(f"model did not return a JSON array: {err}") from err
    else:
        values = content
    if not isinstance(values, list) or len(values) != expected:
        raise TranslationError(
            f"expected {expected} translations, got "
            f"{len(values) if isinstance(values, list) else 'not a list'}"
        )
    return [str(v) for v in values]


def _strip_code_fence(text: str) -> str:
    text = text.strip()
    if text.startswith("```"):
        text = text.split("\n", 1)[-1]
        if text.rstrip().endswith("```"):
            text = text.rstrip()[:-3]
    return text.strip()
