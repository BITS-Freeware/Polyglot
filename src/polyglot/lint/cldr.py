"""CLDR plural categories required per language.

This is a reference table of the plural categories each language needs for
its plural rules (per CLDR). A translation of a plural string must provide
every category the target language requires.

The table covers the most common app languages. For a locale not in the
table, only the universal ``other`` category is required, which is always
safe.
"""

from __future__ import annotations

# locale -> set of required plural categories
_PLURAL_CATEGORIES: dict[str, frozenset[str]] = {
    "en": frozenset({"one", "other"}),
    "fr": frozenset({"one", "other"}),
    "de": frozenset({"one", "other"}),
    "es": frozenset({"one", "other"}),
    "it": frozenset({"one", "other"}),
    "pt": frozenset({"one", "other"}),
    "nl": frozenset({"one", "other"}),
    "sv": frozenset({"one", "other"}),
    "da": frozenset({"one", "other"}),
    "no": frozenset({"one", "other"}),
    "fi": frozenset({"one", "other"}),
    "ru": frozenset({"one", "few", "many", "other"}),
    "pl": frozenset({"one", "few", "many", "other"}),
    "uk": frozenset({"one", "few", "many", "other"}),
    "cs": frozenset({"one", "few", "many", "other"}),
    "sk": frozenset({"one", "few", "many", "other"}),
    "ar": frozenset({"zero", "one", "two", "few", "many", "other"}),
    "he": frozenset({"one", "two", "many", "other"}),
    "ja": frozenset({"other"}),
    "ko": frozenset({"other"}),
    "zh": frozenset({"other"}),
    "th": frozenset({"other"}),
    "vi": frozenset({"other"}),
    "id": frozenset({"other"}),
    "ms": frozenset({"other"}),
    "hi": frozenset({"one", "other"}),
    "bn": frozenset({"one", "other"}),
    "ta": frozenset({"one", "other"}),
    "te": frozenset({"one", "other"}),
    "mr": frozenset({"one", "other"}),
    "gu": frozenset({"one", "other"}),
    "pa": frozenset({"one", "other"}),
    "ro": frozenset({"one", "few", "other"}),
    "bg": frozenset({"one", "other"}),
    "hr": frozenset({"one", "few", "many", "other"}),
    "sr": frozenset({"one", "few", "many", "other"}),
    "bs": frozenset({"one", "few", "many", "other"}),
    "sl": frozenset({"one", "two", "few", "other"}),
    "lt": frozenset({"one", "few", "many", "other"}),
    "lv": frozenset({"one", "few", "many", "other"}),
    "et": frozenset({"one", "other"}),
    "el": frozenset({"one", "other"}),
    "hu": frozenset({"one", "other"}),
    "tr": frozenset({"other"}),
    "fa": frozenset({"one", "other"}),
    "sw": frozenset({"one", "other"}),
    "am": frozenset({"one", "other"}),
    "ca": frozenset({"one", "other"}),
    "gl": frozenset({"one", "other"}),
    "is": frozenset({"one", "other"}),
    "ga": frozenset({"one", "two", "few", "many", "other"}),
    "cy": frozenset({"zero", "one", "two", "few", "many", "other"}),
    "mt": frozenset({"zero", "one", "two", "few", "many", "other"}),
    "be": frozenset({"one", "few", "many", "other"}),
    "kk": frozenset({"other"}),
    "az": frozenset({"other"}),
    "hy": frozenset({"one", "other"}),
    "ka": frozenset({"one", "other"}),
    "mk": frozenset({"one", "other"}),
    "sq": frozenset({"one", "other"}),
    "mn": frozenset({"other"}),
    "my": frozenset({"other"}),
    "km": frozenset({"other"}),
    "lo": frozenset({"other"}),
    "ne": frozenset({"one", "other"}),
    "ur": frozenset({"one", "other"}),
    "ps": frozenset({"one", "other"}),
    "sd": frozenset({"one", "other"}),
    "si": frozenset({"one", "other"}),
    "kn": frozenset({"one", "other"}),
    "ml": frozenset({"one", "other"}),
    "or": frozenset({"one", "other"}),
    "as": frozenset({"one", "other"}),
    "sa": frozenset({"one", "other"}),
    "zu": frozenset({"one", "other"}),
    "xh": frozenset({"one", "other"}),
    "af": frozenset({"one", "other"}),
    "st": frozenset({"one", "other"}),
    "tn": frozenset({"one", "other"}),
    "so": frozenset({"one", "other"}),
    "om": frozenset({"one", "other"}),
    "ti": frozenset({"one", "other"}),
    "gn": frozenset({"one", "other"}),
    "eo": frozenset({"one", "other"}),
    "la": frozenset({"one", "other"}),
    "cu": frozenset({"one", "other"}),
    "br": frozenset({"one", "two", "few", "many", "other"}),
    "gd": frozenset({"one", "two", "few", "many", "other"}),
    "kv": frozenset({"one", "few", "many", "other"}),
    "os": frozenset({"one", "other"}),
    "se": frozenset({"one", "few", "many", "other"}),
}

# Universal fallback: every language has "other".
_DEFAULT = frozenset({"other"})


def plural_categories(locale: str) -> frozenset[str]:
    """Return the plural categories required for a locale.

    Unknown locales fall back to ``{"other"}``, which is always required.
    """
    return _PLURAL_CATEGORIES.get(locale, _DEFAULT)
