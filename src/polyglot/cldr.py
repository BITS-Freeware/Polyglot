"""What CLDR says about the plural categories of a language."""

from __future__ import annotations

from dataclasses import dataclass

from polyglot.cldr_data import RULES
from polyglot.locales import fallbacks

_BY_LANGUAGE = {name: rule for names, rule in RULES for name in names.split()}
# Where "many" starts in languages like French: at a million, and an app
# without that form falls back to "other", which is how it has always read.
_LARGE = 1_000_000


@dataclass(frozen=True)
class Plurals:
    """The plural categories of one language."""

    # category -> the first integers in it, such as "1, 21, 31, …"
    integers: dict[str, str]
    is_known: bool = True

    @property
    def required(self) -> list[str]:
        """The categories that a translation must have.

        A category that only fractions or millions reach isn't one of them.
        """
        return [
            name
            for name, text in self.integers.items()
            if name == "other" or _is_common(text)
        ]

    def allows(self, category: str) -> bool:
        """True if the category is of use.

        Apple systems use ``zero`` for 0 in every language.
        """
        return not self.is_known or category in self.integers or category == "zero"

    def is_one_number(self, category: str) -> bool:
        """True if the category is for one integer, which a text can spell out."""
        return category == "zero" or self.integers.get(category, "").isdigit()


def _is_common(integers: str) -> bool:
    first = integers.split(",")[0].split("~")[0].strip()
    return first.isdigit() and int(first) < _LARGE


def plurals(locale: str) -> Plurals:
    """The categories for a locale: its own, or those of its language."""
    for name in fallbacks(locale):
        if name in _BY_LANGUAGE:
            return Plurals(_BY_LANGUAGE[name])
    return Plurals({"other": ""}, is_known=False)
