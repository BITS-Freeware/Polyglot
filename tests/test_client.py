"""Tests for the HTTP client, against a local server."""

from __future__ import annotations

import pytest

from polyglot.errors import InputError
from polyglot.translate.client import MAX_TRIES, Client, TranslationError

ROW = '[{"id": "1", "text": "a"}]'


def _client(**more) -> tuple[Client, list[float]]:
    client = Client.from_env()
    waits: list[float] = []
    client.sleep = waits.append
    for name, value in more.items():
        setattr(client, name, value)
    return client, waits


def test_request(model) -> None:
    client, _ = _client()
    assert client.complete("sys", ROW) == '{"1": "\\u00aba\\u00bb"}'
    assert model.paths == ["/v1/chat/completions"]
    assert model.headers[0]["Authorization"] == "Bearer test-key"
    assert model.requests[0]["messages"][0] == {"role": "system", "content": "sys"}


def test_the_full_address_works_too(model) -> None:
    client, _ = _client()
    client.base_url += "/chat/completions/"
    client.complete("", ROW)
    assert model.paths == ["/v1/chat/completions"]


def test_no_key_sends_no_header(model, monkeypatch) -> None:
    monkeypatch.setenv("POLYGLOT_API_KEY", "")
    Client.from_env().complete("", ROW)
    assert "Authorization" not in model.headers[0]


def test_retries_wait_longer_each_time(model) -> None:
    client, waits = _client()
    model.failures = [(429, {}), (503, {"Retry-After": "7"}), (500, {})]
    client.complete("", ROW)
    assert waits == [1.0, 7.0, 4.0]


def test_a_long_wait_is_capped(model) -> None:
    client, waits = _client()
    model.failures = [(429, {"Retry-After": "86400"}), (429, {"Retry-After": "soon"})]
    client.complete("", ROW)
    assert waits == [60.0, 2.0]


def test_gives_up(model) -> None:
    client, waits = _client()
    model.failures = [(429, {})] * 10
    with pytest.raises(TranslationError, match="HTTP 429"):
        client.complete("", ROW)
    assert len(model.requests) == MAX_TRIES
    assert len(waits) == MAX_TRIES - 1


def test_a_refusal_is_not_retried(model) -> None:
    client, _ = _client()
    model.failures = [(401, {})]
    with pytest.raises(TranslationError, match='HTTP 401: {"error": "no"}'):
        client.complete("", ROW)
    assert len(model.requests) == 1


def test_redirects_are_not_followed(model) -> None:
    client, _ = _client()
    model.failures = [(302, {"Location": "http://example.com/"})]
    with pytest.raises(TranslationError, match="HTTP 302"):
        client.complete("", ROW)


def test_no_connection() -> None:
    waits: list[float] = []
    client = Client("http://127.0.0.1:9", "m", sleep=waits.append)
    with pytest.raises(TranslationError, match="can't reach http://127.0.0.1:9/chat"):
        client.complete("", ROW)
    assert waits == [1.0, 2.0, 4.0, 8.0]


@pytest.mark.parametrize("url", ["file:///etc/passwd", "example.com/v1", "ftp://a", ""])
def test_only_http_addresses(url: str) -> None:
    with pytest.raises(InputError):
        Client(url, "m")


def test_a_key_that_http_cannot_carry(model) -> None:
    client, _ = _client(api_key="a\nb")
    with pytest.raises(TranslationError, match="can't send"):
        client.complete("", ROW)


def test_content_parts(model) -> None:
    client, _ = _client()
    model.raw = [[{"type": "text", "text": "a"}, {"type": "text", "text": "b"}]]
    assert client.complete("", ROW) == "ab"


@pytest.mark.parametrize("content", [None, 3, [1]])
def test_an_answer_without_text(model, content: object) -> None:
    client, _ = _client()
    model.raw = [content]
    with pytest.raises(TranslationError):
        client.complete("", ROW)
