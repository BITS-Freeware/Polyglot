"""Tests for the translation orchestrator (translate/orchestrator.py).

A real HTTP server is started on a local port so no real model endpoint is
ever called. The server returns masked translations (with the ⟦i⟧ tokens)
and the orchestrator is expected to unmask them.
"""

from __future__ import annotations

import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

from polyglot.lint.model import Normalized
from polyglot.memory import TranslationMemory
from polyglot.translate.client import Client
from polyglot.translate.orchestrator import translate_normalized

L = "⟦"  # U+27E6
R = "⟧"  # U+27E7
GREETING_FR = "Bonjour %@, vous avez %1$d articles"


class _Handler(BaseHTTPRequestHandler):
    payloads: list[dict] = []
    request_count = 0
    success_count = 0

    def do_POST(self) -> None:  # noqa: N802
        length = int(self.headers.get("Content-Length", 0))
        body = json.loads(self.rfile.read(length))
        self.server.requests.append(body)  # type: ignore[attr-defined]
        _Handler.request_count += 1
        resp = _Handler.payloads[_Handler.success_count]
        _Handler.success_count += 1
        payload = json.dumps(resp).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(payload)

    def log_message(self, format: str, *args: object) -> None:  # silence
        pass


@pytest.fixture
def server():
    _Handler.payloads = []
    _Handler.request_count = 0
    _Handler.success_count = 0
    srv = HTTPServer(("127.0.0.1", 0), _Handler)
    srv.requests = []  # type: ignore[attr-defined]
    thread = threading.Thread(target=srv.serve_forever, daemon=True)
    thread.start()
    yield srv
    srv.shutdown()
    thread.join()


def _client(srv: HTTPServer) -> Client:
    port = srv.server_address[1]
    return Client(
        base_url=f"http://127.0.0.1:{port}/v1/chat/completions",
        model="test-model",
        api_key="test-key",
    )


def _ok(content: str) -> dict:
    return {"choices": [{"message": {"content": content}}]}


def _normalized() -> Normalized:
    return Normalized(
        source_locale="en",
        values={
            "en": {
                "greeting": {"": "Hello %@, you have %1$d items"},
                "plain": {"": "Settings"},
            }
        },
    )


def test_translates_and_unmasks(server) -> None:
    _Handler.payloads = [
        _ok(json.dumps([f"Bonjour {L}0{R}, vous avez {L}1{R} articles", "Paramètres"]))
    ]
    client = _client(server)
    memory = TranslationMemory()
    result = translate_normalized(_normalized(), client, memory, ["fr"])

    assert result.normalized.value("fr", "greeting") == GREETING_FR
    assert result.normalized.value("fr", "plain") == "Paramètres"
    assert result.needs_review == {}
    assert result.from_model == 2
    # The model saw masked strings, not raw placeholders.
    prompt = server.requests[0]["messages"][0]["content"]  # type: ignore[attr-defined]
    assert "Hello ⟦0⟧, you have ⟦1⟧ items" in prompt
    assert "%@" not in prompt


def test_memory_is_reused_without_calling_model(server) -> None:
    memory = TranslationMemory()
    memory.store("en", "Hello %@, you have %1$d items", "fr", GREETING_FR)
    memory.store("en", "Settings", "fr", "Paramètres")
    client = _client(server)
    result = translate_normalized(_normalized(), client, memory, ["fr"])

    assert result.normalized.value("fr", "greeting") == GREETING_FR
    assert result.from_memory == 2
    assert result.from_model == 0
    assert len(server.requests) == 0  # type: ignore[attr-defined]


def test_bad_translation_flagged_needs_review(server) -> None:
    # The model drops the placeholders -> the gate must flag the key.
    _Handler.payloads = [_ok(json.dumps(["Bonjour, vous avez articles", "Paramètres"]))]
    client = _client(server)
    memory = TranslationMemory()
    result = translate_normalized(_normalized(), client, memory, ["fr"])

    assert "greeting" in result.needs_review.get("fr", set())
    assert "plain" not in result.needs_review.get("fr", set())


def test_existing_target_values_are_not_retranslated(server) -> None:
    normalized = _normalized()
    normalized.values["fr"] = {"greeting": {"": "already translated"}}
    _Handler.payloads = [_ok(json.dumps(["Paramètres"]))]
    client = _client(server)
    memory = TranslationMemory()
    result = translate_normalized(normalized, client, memory, ["fr"])

    assert result.normalized.value("fr", "greeting") == "already translated"
    assert result.normalized.value("fr", "plain") == "Paramètres"
    assert result.from_model == 1
    # Only the missing "plain" string was sent to the model.
    prompt = server.requests[0]["messages"][0]["content"]  # type: ignore[attr-defined]
    assert "Settings" in prompt
    assert "Hello" not in prompt
