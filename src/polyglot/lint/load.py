"""Load string files into a normalized set for linting.

Input model (decision 0002):

- A single ``.xcstrings`` file is the canonical multi-locale input; its
  source language and all localizations come from the file itself.
- Any other format is one locale per file. The locale for such a file is its
  filename stem (``fr.strings`` -> ``fr``).
- The source locale is the ``--source`` value if given, otherwise the
  ``sourceLanguage`` of an ``.xcstrings`` file, otherwise ``en``.
"""

from __future__ import annotations

from pathlib import Path

from polyglot import flat_json, formats, strings, stringsdict, xcstrings
from polyglot.lint.model import (
    Normalized,
    from_flat_json,
    from_strings,
    from_stringsdict,
    from_xcstrings,
)


class LintInputError(ValueError):
    """The lint input could not be normalized."""


def _normalize_one(path: Path) -> Normalized:
    """Normalize a single file to a one-locale (or multi) Normalized."""
    fmt = formats.format_for_name(path.name)
    data = path.read_bytes()
    if fmt == "xcstrings":
        return from_xcstrings(xcstrings.parse(data))
    if fmt == "strings":
        locale = path.stem
        return from_strings(strings.parse(data), locale)
    if fmt == "stringsdict":
        locale = path.stem
        return from_stringsdict(stringsdict.parse(data), locale)
    if fmt == "json":
        locale = path.stem
        return from_flat_json(flat_json.parse(data), locale)
    raise LintInputError(f"unsupported format for {path.name}")


def load(paths: list[str | Path], source: str | None = None) -> Normalized:
    """Normalize one or more files into a single Normalized set."""
    if not paths:
        raise LintInputError("no input files")

    normalized: Normalized | None = None
    for raw in paths:
        path = Path(raw)
        if not path.exists():
            raise LintInputError(f"no such file: {path}")
        one = _normalize_one(path)
        if normalized is None:
            normalized = one
        else:
            _merge(normalized, one)

    assert normalized is not None
    if source is not None:
        normalized.source_locale = source
    elif normalized.source_locale in ("", None):
        normalized.source_locale = "en"
    return normalized


def _merge(target: Normalized, other: Normalized) -> None:
    """Merge ``other``'s locales into ``target`` (keys are additive)."""
    for locale, keys in other.values.items():
        target.values.setdefault(locale, {}).update(keys)
