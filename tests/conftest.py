"""Shared fixtures: a fake model endpoint, and short ways to write catalogs."""

from __future__ import annotations

import json
import threading
from collections.abc import Callable, Iterator
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

# What the fake model does with one row of a prompt.
Answer = Callable[[dict], str]


class FakeModel:
    """A chat completions endpoint on a local port."""

    def __init__(self) -> None:
        self.requests: list[dict] = []
        self.paths: list[str] = []
        self.headers: list[dict[str, str]] = []
        # Status codes to send before the first good answer.
        self.failures: list[tuple[int, dict[str, str]]] = []
        # Contents to send as they are, before translating.
        self.raw: list[object] = []
        self.answer: Answer = lambda row: f"«{row['text']}»"

    @property
    def rows(self) -> list[dict]:
        """Every row of every prompt."""
        return [
            row
            for body in self.requests
            for row in json.loads(body["messages"][1]["content"])
        ]

    def reply(self, body: dict) -> bytes:
        rows = json.loads(body["messages"][-1]["content"])
        content: object = json.dumps({row["id"]: self.answer(row) for row in rows})
        if self.raw:
            content = self.raw.pop(0)
        return json.dumps({"choices": [{"message": {"content": content}}]}).encode()


@pytest.fixture
def model(monkeypatch) -> Iterator[FakeModel]:
    """A fake model, with the environment variables that point to it."""
    fake = FakeModel()

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self) -> None:  # noqa: N802
            body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            fake.requests.append(body)
            fake.paths.append(self.path)
            fake.headers.append(dict(self.headers.items()))
            status, headers = fake.failures.pop(0) if fake.failures else (200, {})
            data = fake.reply(body) if status == 200 else b'{"error": "no"}'
            self.send_response(status)
            for name, value in headers.items():
                self.send_header(name, value)
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def log_message(self, format: str, *args: object) -> None:
            pass

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    thread = threading.Thread(target=server.serve_forever, args=(0.01,), daemon=True)
    thread.start()
    address = f"http://127.0.0.1:{server.server_address[1]}/v1"
    monkeypatch.setenv("POLYGLOT_BASE_URL", address)
    monkeypatch.setenv("POLYGLOT_MODEL", "test-model")
    monkeypatch.setenv("POLYGLOT_API_KEY", "test-key")
    monkeypatch.setattr("time.sleep", lambda seconds: None)
    yield fake
    server.shutdown()
    server.server_close()
    thread.join()
