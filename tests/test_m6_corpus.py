"""M6: real-world corpus end-to-end.

Loads the hand-written ``corpus.xcstrings`` fixture (nested plurals, device
variations, RTL, emoji, long German compounds) and proves the two M6
requirements with real command output:

1. A lint pass over the whole corpus reports no error-severity issues.
2. A fake-server translate pass over the whole corpus works: every string is
   masked before it reaches the (fake) model, unmasked on the way back, all
   keys are present in the target locale, and the lint gate stays clean.

The fake server is a local HTTP server that echoes the masked strings back
verbatim (identity translation), so no real model endpoint is ever called.
"""

from __future__ import annotations

import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

import pytest

from polyglot.lint.config import Config
from polyglot.lint.engine import run_checks
from polyglot.lint.load import load
from polyglot.memory import TranslationMemory
from polyglot.translate.client import Client
from polyglot.translate.orchestrator import translate_normalized

FIXTURE = Path(__file__).parent / "fixtures" / "corpus.xcstrings"
TARGET = "es"  # not in the corpus, so every string goes through the model


class _Handler(BaseHTTPRequestHandler):
    """Identity fake model: echo the masked strings back unchanged."""

    requests: list[dict] = []

    def do_POST(self) -> None:  # noqa: N802
        length = int(self.headers.get("Content-Length", 0))
        body = json.loads(self.rfile.read(length))
        _Handler.requests.append(body)
        # The prompt is a prefix line followed by a JSON array of masked
        # strings. Take the array and echo it back as the model's answer.
        content = body["messages"][0]["content"]
        masked = json.loads(content.split("\n", 1)[1])
        payload = json.dumps(
            {"choices": [{"message": {"content": json.dumps(masked)}}]}
        ).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(payload)

    def log_message(self, format: str, *args: object) -> None:  # silence
        pass


@pytest.fixture
def server():
    _Handler.requests = []
    srv = HTTPServer(("127.0.0.1", 0), _Handler)
    thread = threading.Thread(target=srv.serve_forever, daemon=True)
    thread.start()
    yield srv
    srv.shutdown()
    thread.join()


def _client(srv: HTTPServer) -> Client:
    port = srv.server_address[1]
    return Client(
        base_url=f"http://127.0.0.1:{port}/v1/chat/completions",
        model="fake-model",
        api_key="fake-key",
    )


def test_corpus_lint_pass_is_clean() -> None:
    normalized = load([FIXTURE])
    assert normalized.source_locale == "en"
    # All the tricky cases are present in the corpus.
    assert "items.count" in normalized
    assert "device.greeting" in normalized
    assert "emoji.celebrate" in normalized
    assert "long.german.compound" in normalized
    # RTL locales are loaded.
    assert "ar" in normalized.locales()
    assert "he" in normalized.locales()

    issues = run_checks(normalized, Config())
    errors = [i for i in issues if i.severity == "error"]
    assert errors == [], f"corpus lint errors: {errors}"


def test_corpus_translate_pass_with_fake_server(server) -> None:
    normalized = load([FIXTURE])
    client = _client(server)
    memory = TranslationMemory()
    result = translate_normalized(normalized, client, memory, [TARGET])

    # Every key was translated into the target locale.
    out = result.normalized
    for key in normalized:
        assert key in out.values[TARGET], f"{key} missing in {TARGET}"

    # The model saw masked strings, never raw placeholders.
    prompt = _Handler.requests[0]["messages"][0]["content"]
    assert "\u27e6" in prompt  # ⟦ token present
    assert "%@" not in prompt
    assert "{count}" not in prompt
    assert "{name}" not in prompt

    # Placeholders were restored on the way back (identity fake server).
    assert out.value(TARGET, "settings.title") == "Settings"
    assert out.value(TARGET, "items.count", "plural:one") == "{count} item"
    assert out.value(TARGET, "device.greeting", "device:iphone") == (
        "Welcome to your iPhone, {name}"
    )

    # Every string went through the model (target locale was empty).
    assert result.from_model == 7
    assert result.from_memory == 0

    # The lint gate stayed clean for the target locale.
    assert result.needs_review.get(TARGET, set()) == set()
