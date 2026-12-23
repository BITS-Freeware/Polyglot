"""Locale identifiers: spelling, fallback, and the locale in a file's path."""

from __future__ import annotations

import re
from collections.abc import Iterable, Iterator

from polyglot.cldr_data import RULES
from polyglot.errors import InputError

_LOCALE = re.compile(r"[A-Za-z]{2,3}([-_][A-Za-z0-9]{2,8})*")
# Languages that no plural rule names, but that apps are translated into.
_MORE = (
    "ab ay ba bi ch cr dsb dv dz fj gn iw in ku ky la mi mh na nv qu rn rw sa sah tet"
)
_LANGUAGES = {
    locale.split("-")[0]
    for languages in [_MORE, *(names for names, _ in RULES)]
    for locale in languages.split()
}


def canonical(locale: str) -> str:
    """The usual spelling, such as ``zh-Hant-TW`` for ``zh_hant_tw``."""
    first, *rest = re.split(r"[-_]", locale)
    subtags = [first.lower()]
    for part in rest:
        if len(part) == 4 and part.isalpha():
            subtags.append(part.title())
        elif len(part) <= 3:
            subtags.append(part.upper())
        else:
            subtags.append(part.lower())
    return "-".join(subtags)


def fallbacks(locale: str) -> Iterator[str]:
    """``zh-Hant-TW``, then ``zh-Hant``, then ``zh``."""
    parts = canonical(locale).split("-")
    for end in range(len(parts), 0, -1):
        yield "-".join(parts[:end])


def is_known(text: str) -> bool:
    """True if ``text`` is a locale of a language that CLDR knows."""
    return (
        _LOCALE.fullmatch(text) is not None
        and canonical(text).split("-")[0] in _LANGUAGES
    )


def match(locale: str, existing: Iterable[str]) -> str | None:
    """The spelling that ``existing`` has for ``locale``."""
    names = list(existing)
    if locale in names:
        return locale
    wanted = canonical(locale)
    return next((name for name in names if canonical(name) == wanted), None)


def check(locale: str) -> str:
    """Return ``locale``, or refuse what can't be one (it names files)."""
    if _LOCALE.fullmatch(locale) is None:
        raise InputError(f"not a locale: {locale!r}")
    return locale
