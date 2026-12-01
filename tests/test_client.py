"""Tests for the translation client (translate/client.py).

A real HTTP server is started on a local port so no real model endpoint is
ever called.
"""

from __future__ import annotations

import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

from polyglot.translate.client import (
    Client,
    TranslationError,
    batch_strings,
)


class _Handler(BaseHTTPRequestHandler):
    # Class-level config set by the test.
    payloads: list[dict] = []
    request_count = 0  # every POST received
    success_count = 0  # every 200 sent
    fail_first_n = 0  # first N requests return 429

    def do_POST(self) -> None:  # noqa: N802
        length = int(self.headers.get("Content-Length", 0))
        body = json.loads(self.rfile.read(length))
        self.server.requests.append(body)  # type: ignore[attr-defined]
        _Handler.request_count += 1
        if _Handler.request_count <= _Handler.fail_first_n:
            self.send_response(429)
            self.end_headers()
            self.wfile.write(b'{"error": "rate limited"}')
            return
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
    _Handler.fail_first_n = 0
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


def _ok_response(content: str) -> dict:
    return {"choices": [{"message": {"content": content}}]}


def test_batch_strings_by_count() -> None:
    strings = [f"s{i}" for i in range(100)]
    batches = batch_strings(strings, max_count=40, max_chars=10000)
    assert [len(b) for b in batches] == [40, 40, 20]


def test_batch_strings_by_chars() -> None:
    strings = ["a" * 100, "b" * 100, "c" * 100]
    batches = batch_strings(strings, max_count=40, max_chars=250)
    assert [len(b) for b in batches] == [2, 1]


def test_single_long_string_gets_own_batch() -> None:
    batches = batch_strings(["x" * 1000], max_count=40, max_chars=6000)
    assert batches == [["x" * 1000]]


def test_translate_batch_roundtrip(server) -> None:
    _Handler.payloads = [_ok_response(json.dumps(["bonjour", "au revoir"]))]
    _Handler.request_count = 0
    _Handler.success_count = 0
    client = _client(server)
    result = client.translate_batch("en", "fr", ["hello", "goodbye"])
    assert result == ["bonjour", "au revoir"]
    # The request carried the model and a prompt mentioning the locales.
    req = server.requests[0]  # type: ignore[attr-defined]
    assert req["model"] == "test-model"
    assert "en" in req["messages"][0]["content"]
    assert "fr" in req["messages"][0]["content"]


def test_translate_batches_multiple(server) -> None:
    # 5 strings, batch size 2 -> 3 batches.
    _Handler.payloads = [
        _ok_response(json.dumps(["t1", "t2"])),
        _ok_response(json.dumps(["t3", "t4"])),
        _ok_response(json.dumps(["t5"])),
    ]
    _Handler.request_count = 0
    _Handler.success_count = 0
    client = _client(server)
    result = client.translate("en", "fr", ["a", "b", "c", "d", "e"], max_count=2)
    assert result == ["t1", "t2", "t3", "t4", "t5"]
    assert len(server.requests) == 3  # type: ignore[attr-defined]


def test_retries_on_429(server) -> None:
    _Handler.payloads = [_ok_response(json.dumps(["ok"]))]
    _Handler.fail_first_n = 2
    _Handler.request_count = 0
    _Handler.success_count = 0
    sleeps: list[float] = []
    client = Client(
        base_url=f"http://127.0.0.1:{server.server_address[1]}/v1/chat/completions",
        model="m",
        api_key="k",
        _sleep=sleeps.append,
    )
    result = client.translate_batch("en", "fr", ["hi"])
    assert result == ["ok"]
    assert len(sleeps) == 2  # two rate-limit retries before success


def test_gives_up_after_max_retries(server) -> None:
    _Handler.fail_first_n = 99
    _Handler.request_count = 0
    _Handler.success_count = 0
    client = Client(
        base_url=f"http://127.0.0.1:{server.server_address[1]}/v1/chat/completions",
        model="m",
        api_key="k",
        _sleep=lambda _s: None,
    )
    with pytest.raises(TranslationError):
        client.translate_batch("en", "fr", ["hi"])


def test_wrong_count_raises(server) -> None:
    _Handler.payloads = [_ok_response(json.dumps(["only-one"]))]
    _Handler.request_count = 0
    _Handler.success_count = 0
    client = _client(server)
    with pytest.raises(TranslationError):
        client.translate_batch("en", "fr", ["a", "b"])


def test_code_fence_stripped(server) -> None:
    _Handler.payloads = [_ok_response('```json\n["hola"]\n```')]
    _Handler.request_count = 0
    _Handler.success_count = 0
    client = _client(server)
    assert client.translate_batch("en", "es", ["hello"]) == ["hola"]
