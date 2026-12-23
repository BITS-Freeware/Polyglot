"""Short ways to write what the tests need."""

from __future__ import annotations

import json
from pathlib import Path

from polyglot.lint.config import Config
from polyglot.lint.engine import run_checks
from polyglot.lint.model import Normalized


def unit(value: str, state: str = "translated") -> dict:
    """A localization with one string."""
    return {"stringUnit": {"state": state, "value": value}}


def plural(**forms: str) -> dict:
    """A localization that varies by plural."""
    return {"variations": {"plural": {name: unit(v) for name, v in forms.items()}}}


def catalog(strings: dict, source: str = "en") -> bytes:
    """A catalog as Xcode writes it."""
    data = {"sourceLanguage": source, "strings": strings, "version": "1.0"}
    return json.dumps(
        data, indent=2, ensure_ascii=False, separators=(",", " : ")
    ).encode()


def write(path: Path, data: bytes | str) -> str:
    """Write a file and its folders; return the path for the command line."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data.encode() if isinstance(data, str) else data)
    return str(path)


def strings(locales: dict[str, dict], **more) -> Normalized:
    """A set of strings from ``{locale: {key: value or {label: value}}}``."""
    values = {
        locale: {
            key: value if isinstance(value, dict) else {"": value}
            for key, value in keys.items()
        }
        for locale, keys in locales.items()
    }
    return Normalized(source_locale="en", values=values, **more)


def found(n: Normalized, check: str, config: Config | None = None) -> list[tuple]:
    """(severity, locale, variant, message) of one check's issues."""
    return [
        (i.severity, i.locale, i.variant, i.message)
        for i in run_checks(n, config or Config())
        if i.check == check
    ]


def pair(source: object, target: object, check: str, locale: str = "fr") -> list[tuple]:
    """(severity, message) for one key in English and another locale."""
    issues = found(strings({"en": {"k": source}, locale: {"k": target}}), check)
    return [(severity, message) for severity, _, _, message in issues]
