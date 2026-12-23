"""CLDR plural category check.

Every set of plural forms must have the categories that whole numbers reach
in its language. A missing one is an error, because the app then shows
another form with the wrong grammar. One that the language doesn't have is
a warning: it's never shown.
"""

from __future__ import annotations

from polyglot import labels
from polyglot.cldr import plurals
from polyglot.lint.issue import Issue
from polyglot.lint.model import Normalized


def check_plural(normalized: Normalized) -> list[Issue]:
    """Report missing and extra plural categories per locale."""
    issues: list[Issue] = []
    source = normalized.source_locale
    for key in normalized:
        source_groups = labels.plural_groups(normalized.filled(source, key))
        for locale in normalized.locales():
            variants = normalized.filled(locale, key)
            groups = labels.plural_groups(variants)
            if source_groups and variants and not groups:
                # A string without forms is right only where one is enough.
                groups = {name: {"other"} for name in list(source_groups)[:1]}
            for name, categories in groups.items():
                issues += _check_group(key, locale, name, categories)
    return issues


def _check_group(key: str, locale: str, name: str, categories: set[str]) -> list[Issue]:
    rules = plurals(locale)
    issues = []
    missing = [c for c in rules.required if c not in categories]
    if missing:
        numbers = [f"{c} ({n})" for c in missing if (n := rules.integers[c])]
        listed = ", ".join(numbers or missing)
        message = f"missing plural categories for {locale}: {listed}"
        issues.append(Issue("plural", "error", key, locale, message, _set_name(name)))
    extra = sorted(c for c in categories if not rules.allows(c))
    if extra:
        message = f"plural categories that {locale} doesn't have: {', '.join(extra)}"
        issues.append(Issue("plural", "warning", key, locale, message, _set_name(name)))
    return issues


def _set_name(label: str) -> str:
    """The variation that holds the forms, such as "sub:files"."""
    return labels.join([step for step in labels.split(label) if step[0] != "plural"])
