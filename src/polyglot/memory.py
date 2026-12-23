"""Translation memory: reuse past approved translations.

A translation memory is a JSON file::

    {
      "en": {
        "Hello, %1$@": {"fr": "Bonjour, %1$@"},
        "%d items": {"pl": "%d elementu", "pl|few": "%d elementy"}
      }
    }

i.e. ``{source_locale: {source_text: {target: translation}}}``. The target
of a plural form has its category, because one source form can have several
translations.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from polyglot import jsontext, labels
from polyglot.errors import InputError
from polyglot.tables import write_file

_Data = dict[str, dict[str, dict[str, str]]]


class TranslationMemory:
    """A read/write store of approved translations."""

    def __init__(self, data: _Data | None = None) -> None:
        self.data: _Data = data if data is not None else {}

    @classmethod
    def load(cls, path: str | Path) -> TranslationMemory:
        """Load a memory from a JSON file (no file yet: an empty memory)."""
        try:
            data = jsontext.loads(Path(path).read_bytes())
        except FileNotFoundError:
            return cls()
        except OSError as exc:
            raise InputError(f"{path}: {exc.strerror}") from exc
        except InputError as exc:
            raise InputError(f"{path}: {exc}") from exc
        if not _is_memory(data):
            raise InputError(f"{path}: not a translation memory")
        return cls(data)

    def save(self, path: str | Path) -> None:
        """Write the memory to a JSON file, creating parents as needed."""
        text = json.dumps(self.data, indent=2, ensure_ascii=False, sort_keys=True)
        write_file(Path(path), (text + "\n").encode("utf-8", "surrogatepass"))

    def lookup(
        self, source: str, text: str, target: str, label: str = ""
    ) -> str | None:
        """The approved translation of ``text`` for a variant."""
        by_target = self.data.get(source, {}).get(text, {})
        return by_target.get(_slot(target, label))

    def store(
        self, source: str, text: str, target: str, value: str, label: str = ""
    ) -> None:
        """Record an approved translation."""
        by_text = self.data.setdefault(source, {})
        by_text.setdefault(text, {})[_slot(target, label)] = value

    def __len__(self) -> int:
        return sum(len(t) for by_text in self.data.values() for t in by_text.values())


def _slot(target: str, label: str) -> str:
    category = labels.category(label)
    return f"{target}|{category}" if category else target


def _is_memory(data: Any) -> bool:
    return isinstance(data, dict) and all(
        isinstance(by_text, dict)
        and all(
            isinstance(by_target, dict)
            and all(isinstance(value, str) for value in by_target.values())
            for by_target in by_text.values()
        )
        for by_text in data.values()
    )
