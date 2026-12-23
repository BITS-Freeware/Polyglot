"""Lint configuration: per-key length limits and glossary terms.

Configuration is a TOML file with two optional tables::

    [limits]
    default = 40
    "settings.title" = 20

    [[glossary]]
    term = "do not translate"
    renderings = { fr = "ne pas traduire" }

A limit caps the length of a value in characters; ``default`` is for the
keys that aren't listed. A glossary term must keep its rendering in each
translation; without one for the locale, the term itself.
"""

from __future__ import annotations

import tomllib
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from polyglot.errors import InputError
from polyglot.locales import canonical, fallbacks


@dataclass
class GlossaryTerm:
    """A term that must be preserved in translations."""

    term: str
    # locale -> required rendering (none means the term itself)
    renderings: dict[str, str] = field(default_factory=dict)

    def required(self, locale: str) -> str:
        """The rendering for a locale, or for its language."""
        known = {canonical(name): text for name, text in self.renderings.items()}
        return next((known[n] for n in fallbacks(locale) if n in known), self.term)


@dataclass
class Config:
    """Lint configuration."""

    limits: dict[str, int] = field(default_factory=dict)
    default_limit: int | None = None
    glossary: list[GlossaryTerm] = field(default_factory=list)

    def limit_for(self, key: str) -> int | None:
        """The length limit for a key, or ``None`` if there is none."""
        return self.limits.get(key, self.default_limit)


def _read(path: str | Path) -> dict[str, Any]:
    try:
        return tomllib.loads(Path(path).read_text(encoding="utf-8"))
    except OSError as exc:
        raise InputError(f"{path}: {exc.strerror}") from exc
    except (ValueError, RecursionError) as exc:  # not UTF-8, or not TOML
        raise InputError(f"{path}: {exc}") from exc


def load_config(path: str | Path | None) -> Config:
    """Load a config from a TOML file, or return an empty config."""
    if path is None:
        return Config()
    try:
        return from_dict(_read(path))
    except InputError as exc:
        raise _named(path, exc) from exc


def load_glossary(path: str | Path) -> list[GlossaryTerm]:
    """Load the ``[[glossary]]`` terms of a file of their own."""
    data = _read(path)
    try:
        _only(data, {"glossary"}, "a glossary file")
        return _parse_glossary(data.get("glossary", []))
    except InputError as exc:
        raise _named(path, exc) from exc


def _named(path: str | Path, exc: InputError) -> InputError:
    text = str(exc)
    return exc if text.startswith(f"{path}: ") else InputError(f"{path}: {text}")


def from_dict(data: dict[str, Any]) -> Config:
    """Build a Config from a parsed TOML dict."""
    _only(data, {"limits", "glossary"}, "a config")
    raw_limits = data.get("limits", {})
    if not isinstance(raw_limits, dict):
        raise InputError("'limits' must be a table")
    limits = {key: _limit(key, value) for key, value in raw_limits.items()}
    default = limits.pop("default", None)
    return Config(limits, default, _parse_glossary(data.get("glossary", [])))


def _limit(key: str, value: Any) -> int:
    if isinstance(value, dict):
        raise InputError(f"put quotes around a key with dots in [limits]: {key!r}")
    if not isinstance(value, int) or isinstance(value, bool) or value < 1:
        raise InputError(f"the limit of {key!r} must be a positive integer")
    return value


def _parse_glossary(entries: Any) -> list[GlossaryTerm]:
    if not isinstance(entries, list) or not all(isinstance(e, dict) for e in entries):
        raise InputError("'glossary' must be an array of tables: [[glossary]]")
    return [_parse_term(entry) for entry in entries]


def _parse_term(entry: dict[str, Any]) -> GlossaryTerm:
    _only(entry, {"term", "renderings"}, "a glossary term")
    term, renderings = entry.get("term"), entry.get("renderings", {})
    if not isinstance(term, str) or not term.strip():
        raise InputError("each [[glossary]] entry needs a 'term'")
    if not isinstance(renderings, dict) or not all(
        isinstance(text, str) and text.strip() for text in renderings.values()
    ):
        raise InputError(f"the renderings of {term!r} must be strings by locale")
    return GlossaryTerm(term.strip(), {k: v.strip() for k, v in renderings.items()})


def _only(data: dict[str, Any], names: set[str], what: str) -> None:
    if unknown := sorted(data.keys() - names):
        raise InputError(f"{what} has no setting named {unknown[0]!r}")
