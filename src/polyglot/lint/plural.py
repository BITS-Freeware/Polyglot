"""CLDR plural category check.

A key is a *plural* key when the source locale provides ``plural:*``
variants. Each non-source locale must provide every plural category its
language requires (per CLDR). Missing categories are errors; extra
categories are warnings.
"""

from __future__ import annotations

from polyglot.lint.cldr import plural_categories
from polyglot.lint.issue import Issue
from polyglot.lint.model import Normalized

_PLURAL_PREFIX = "plural:"


def _plural_labels(variants: dict[str, str]) -> set[str]:
    return {
        label[len(_PLURAL_PREFIX) :]
        for label in variants
        if label.startswith(_PLURAL_PREFIX)
    }


def check_plural(normalized: Normalized) -> list[Issue]:
    """Report missing or extra plural categories per locale."""
    issues: list[Issue] = []
    source = normalized.source_locale
    for key in normalized:
        source_variants = normalized.variants(source, key)
        source_cats = _plural_labels(source_variants)
        if not source_cats:
            continue  # not a plural key
        for locale in normalized.locales():
            if locale == source:
                continue
            locale_variants = normalized.variants(locale, key)
            locale_cats = _plural_labels(locale_variants)
            required = plural_categories(locale)
            missing = sorted(required - locale_cats)
            if missing:
                issues.append(
                    Issue(
                        check="plural",
                        severity="error",
                        key=key,
                        locale=locale,
                        message=f"missing plural categories {missing} for {locale}",
                    )
                )
            extra = sorted(locale_cats - required)
            if extra:
                issues.append(
                    Issue(
                        check="plural",
                        severity="warning",
                        key=key,
                        locale=locale,
                        message=f"unexpected plural categories {extra} for {locale}",
                    )
                )
    return issues
