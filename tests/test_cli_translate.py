"""Tests for the ``polyglot translate`` CLI subcommand.

Uses a local fake HTTP server (no real model endpoint) and points the
POLYGLOT_* environment variables at it.
"""

from __future__ import annotations

import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

from polyglot.cli import main

L = "⟦"  # U+27E6
R = "⟧"  # U+27E7


class _Handler(BaseHTTPRequestHandler):
    payloads: list[dict] = []
    success_count = 0

    def do_POST(self) -> None:  # noqa: N802
        length = int(self.headers.get("Content-Length", 0))
        self.rfile.read(length)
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
def server(monkeypatch):
    _Handler.payloads = []
    _Handler.success_count = 0
    srv = HTTPServer(("127.0.0.1", 0), _Handler)
    thread = threading.Thread(target=srv.serve_forever, daemon=True)
    thread.start()
    port = srv.server_address[1]
    monkeypatch.setenv(
        "POLYGLOT_BASE_URL", f"http://127.0.0.1:{port}/v1/chat/completions"
    )
    monkeypatch.setenv("POLYGLOT_MODEL", "test-model")
    monkeypatch.setenv("POLYGLOT_API_KEY", "test-key")
    yield srv
    srv.shutdown()
    thread.join()


def _ok(content: str) -> dict:
    return {"choices": [{"message": {"content": content}}]}


def _write_xcstrings(tmp_path) -> str:
    path = tmp_path / "Localizable.xcstrings"
    path.write_text(
        '{"sourceLanguage": "en", "strings": {'
        '"greeting": {"localizations": {"en": {"stringUnit": {"value": '
        '"Hello %@, you have %1$d items"}}}},'
        '"plain": {"localizations": {"en": {"stringUnit": {"value": '
        '"Settings"}}}}}}'
    )
    return str(path)


def test_translate_requires_target(tmp_path, capsys) -> None:
    path = _write_xcstrings(tmp_path)
    assert main(["translate", str(path)]) == 2
    assert "--target" in capsys.readouterr().err


def test_translate_missing_env_exits_two(tmp_path, capsys, monkeypatch) -> None:
    monkeypatch.delenv("POLYGLOT_BASE_URL", raising=False)
    monkeypatch.delenv("POLYGLOT_MODEL", raising=False)
    path = _write_xcstrings(tmp_path)
    assert main(["translate", "--target", "fr", str(path)]) == 2
    assert "POLYGLOT_BASE_URL" in capsys.readouterr().err


def test_translate_writes_memory_and_reports(server, tmp_path, capsys) -> None:
    _Handler.payloads = [
        _ok(json.dumps([f"Bonjour {L}0{R}, vous avez {L}1{R} articles", "Paramètres"]))
    ]
    path = _write_xcstrings(tmp_path)
    memory = tmp_path / "tm.json"
    cmd = ["translate", "--target", "fr", "--memory", str(memory), str(path)]
    assert main(cmd) == 0
    out = capsys.readouterr().out
    assert "fr: 2 translated" in out
    # Memory was written and is reusable.
    data = json.loads(memory.read_text(encoding="utf-8"))
    assert data["en"]["Settings"]["fr"] == "Paramètres"


def test_translate_json_output(server, tmp_path, capsys) -> None:
    _Handler.payloads = [_ok(json.dumps([f"Bonjour {L}0{R}", "Paramètres"]))]
    path = _write_xcstrings(tmp_path)
    assert main(["translate", "--target", "fr", "--json", str(path)]) == 0
    parsed = json.loads(capsys.readouterr().out)
    assert parsed["translated"]["fr"]["plain"][""] == "Paramètres"
    assert parsed["from_model"] == 2


def test_translate_flags_needs_review(server, tmp_path, capsys) -> None:
    # The model drops the placeholders -> the gate flags the key.
    _Handler.payloads = [_ok(json.dumps(["Bonjour, vous avez articles", "Paramètres"]))]
    path = _write_xcstrings(tmp_path)
    assert main(["translate", "--target", "fr", str(path)]) == 0
    out = capsys.readouterr().out
    assert "needs_review: greeting" in out
