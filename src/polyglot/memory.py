"""Translation memory: reuse past approved translations.

A translation memory (TM) is a JSON file mapping a normalized lookup key
to the approved translation for a target locale. When translating, a key
that is already in the memory is reused verbatim instead of being sent to
the model, so approved strings stay stable across runs.

The lookup key is the source value (the English string). For plural keys
the memory stores one entry per plural category. The file shape is::

    {
      "en": {
        "Hello, %1$@": {"fr": "Bonjour, %1$@"},
        "%d item": {"fr": "%d article"}
      }
    }

i.e. ``{source_locale: {source_value: {target_locale: translation}}}``.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

# {source_locale: {source_value: {target_locale: translation}}}
_TmData = dict[str, dict[str, dict[str, str]]]


class TranslationMemory:
    """A read/write store of approved translations."""

    def __init__(self, data: _TmData | None = None) -> None:
        self.data: _TmData = data or {}

    @classmethod
    def load(cls, path: str | Path) -> TranslationMemory:
        """Load a TM from a JSON file (missing file -> empty memory)."""
        p = Path(path)
        if not p.exists():
            return cls()
        data = json.loads(p.read_text(encoding="utf-8"))
        if not isinstance(data, dict):
            raise ValueError("translation memory must be a JSON object")
        return cls(data)

    def save(self, path: str | Path) -> None:
        """Write the TM to a JSON file, creating parents as needed."""
        p = Path(path)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(
            json.dumps(self.data, indent=2, ensure_ascii=False, sort_keys=True) + "\n",
            encoding="utf-8",
        )

    def lookup(self, source_locale: str, source_value: str, target: str) -> str | None:
        """Return the approved translation for ``source_value`` in ``target``."""
        return self.data.get(source_locale, {}).get(source_value, {}).get(target)

    def store(
        self, source_locale: str, source_value: str, target: str, value: str
    ) -> None:
        """Record an approved translation."""
        self.data.setdefault(source_locale, {}).setdefault(source_value, {})[target] = (
            value
        )

    def __len__(self) -> int:
        total = 0
        for by_value in self.data.values():
            for by_locale in by_value.values():
                total += len(by_locale)
        return total

    def as_dict(self) -> dict[str, Any]:
        return self.data
