"""Lint configuration: per-key length limits and glossary terms.

Configuration is a TOML file (or an in-memory dict in tests) with two
optional tables:

    [limits]
    default = 40
    "settings.title" = 20

    [[glossary]]
    term = "do not translate"
    renderings = { fr = "ne pas traduire" }

``limits`` caps the length of a value (in characters) per key; ``default``
applies to any key not listed. ``glossary`` lists terms that must appear in
each translation, optionally with a required rendering per locale.
"""

from __future__ import annotations

import tomllib
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any


@dataclass
class GlossaryTerm:
    """A term that must be preserved in translations."""

    term: str
    # locale -> required rendering (empty means the term itself)
    renderings: dict[str, str] = field(default_factory=dict)

    def required(self, locale: str) -> str:
        return self.renderings.get(locale, self.term)


@dataclass
class Config:
    """Lint configuration."""

    # key -> max length; empty means no per-key limits
    limits: dict[str, int] = field(default_factory=dict)
    default_limit: int | None = None
    glossary: list[GlossaryTerm] = field(default_factory=list)

    def limit_for(self, key: str) -> int | None:
        """The length limit for a key, or ``None`` if there is none."""
        if key in self.limits:
            return self.limits[key]
        return self.default_limit


def load_config(path: str | Path | None) -> Config:
    """Load a config from a TOML file, or return an empty config."""
    if path is None:
        return Config()
    data = tomllib.loads(Path(path).read_text(encoding="utf-8"))
    return from_dict(data)


def _parse_glossary(entries: Any) -> list[GlossaryTerm]:
    """Build GlossaryTerm objects from a raw TOML glossary array."""
    glossary: list[GlossaryTerm] = []
    for entry in entries or []:
        if not isinstance(entry, dict) or "term" not in entry:
            continue
        renderings = entry.get("renderings", {})
        glossary.append(
            GlossaryTerm(
                term=str(entry["term"]),
                renderings={str(k): str(v) for k, v in renderings.items()},
            )
        )
    return glossary


def load_glossary(path: str | Path) -> list[GlossaryTerm]:
    """Load glossary terms from a standalone ``glossary.toml`` file.

    The file may be a bare array of terms, or a table with a ``glossary``
    array (the same shape used inside a lint config).
    """
    data = tomllib.loads(Path(path).read_text(encoding="utf-8"))
    if isinstance(data, list):
        return _parse_glossary(data)
    if isinstance(data, dict):
        return _parse_glossary(data.get("glossary", []))
    return []


def from_dict(data: dict[str, Any]) -> Config:
    """Build a Config from a parsed TOML dict."""
    limits: dict[str, int] = {}
    default_limit: int | None = None
    raw_limits = data.get("limits", {})
    if isinstance(raw_limits, dict):
        for key, value in raw_limits.items():
            if key == "default":
                default_limit = int(value)
            else:
                limits[key] = int(value)

    return Config(
        limits=limits,
        default_limit=default_limit,
        glossary=_parse_glossary(data.get("glossary", [])),
    )
