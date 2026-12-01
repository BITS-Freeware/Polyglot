"""Normalized view of string files for the lint engine.

Every format is reduced to the same shape: for each locale, a mapping of
variant label to value. The empty label ``""`` is the base string; other
labels name a variation such as ``"plural:one"`` or ``"device:iphone"``.

The lint engine only sees this shape, so it does not depend on any single
file format.
"""

from __future__ import annotations

from collections.abc import Iterator
from dataclasses import dataclass, field
from typing import Any

from polyglot import flat_json, strings, stringsdict, xcstrings


@dataclass
class Normalized:
    """A set of strings normalized across locales and variants."""

    source_locale: str
    # locale -> key -> variant label -> value
    values: dict[str, dict[str, dict[str, str]]] = field(default_factory=dict)

    def locales(self) -> list[str]:
        return list(self.values.keys())

    def keys(self) -> list[str]:
        """Keys present in the source locale, in order."""
        return list(self.values.get(self.source_locale, {}).keys())

    def __iter__(self) -> Iterator[str]:
        return iter(self.keys())

    def variants(self, locale: str, key: str) -> dict[str, str]:
        """Variant label -> value for one key in one locale."""
        return self.values.get(locale, {}).get(key, {})

    def value(self, locale: str, key: str, label: str = "") -> str | None:
        """A single value by locale, key and variant label (base by default)."""
        return self.values.get(locale, {}).get(key, {}).get(label)


def _xcstrings_variants(unit: dict[str, Any]) -> dict[str, str]:
    """Extract base value plus variations from a stringUnit dict."""
    out: dict[str, str] = {}
    if "value" in unit:
        out[""] = unit["value"]
    variations = unit.get("variations")
    if isinstance(variations, dict):
        for group, members in variations.items():
            if not isinstance(members, dict):
                continue
            for name, member in members.items():
                if isinstance(member, dict) and "value" in member:
                    out[f"{group}:{name}"] = member["value"]
    return out


def from_xcstrings(xc: xcstrings.Xcstrings) -> Normalized:
    """Normalize an .xcstrings file."""
    source = xc.source_language()
    values: dict[str, dict[str, str]] = {}
    for key in xc:
        entry = xc.data.get("strings", {}).get(key, {})
        for locale, loc in entry.get("localizations", {}).items():
            unit = loc.get("stringUnit")
            if not isinstance(unit, dict):
                continue
            variants = _xcstrings_variants(unit)
            if variants:
                values.setdefault(locale, {})[key] = variants
    return Normalized(source_locale=source, values=values)


def from_strings(sf: strings.StringsFile, locale: str) -> Normalized:
    """Normalize a .strings file (one locale)."""
    values: dict[str, dict[str, str]] = {locale: {}}
    for entry in sf.entries:
        values[locale][entry.key] = {"": entry.value}
    return Normalized(source_locale=locale, values=values)


def from_flat_json(fj: flat_json.FlatJson, locale: str) -> Normalized:
    """Normalize a flat JSON file (one locale)."""
    values: dict[str, dict[str, str]] = {locale: {}}
    for key, value in fj.data.items():
        values[locale][key] = {"": value}
    return Normalized(source_locale=locale, values=values)


def from_stringsdict(sd: stringsdict.StringsDict, locale: str) -> Normalized:
    """Normalize a .stringsdict file (one locale)."""
    values: dict[str, dict[str, str]] = {locale: {}}
    for key, value in sd.data.items():
        if isinstance(value, str):
            values[locale][key] = {"": value}
        elif isinstance(value, dict):
            variants: dict[str, str] = {}
            if "NSString" in value:
                variants[""] = value["NSString"]
            plural = value.get("NSStringPluralRuleKey")
            if isinstance(plural, dict):
                for name, text in plural.items():
                    if isinstance(text, str):
                        variants[f"plural:{name}"] = text
            variant = value.get("NSStringVariantKey")
            if isinstance(variant, dict):
                for name, text in variant.items():
                    if isinstance(text, str):
                        variants[f"variant:{name}"] = text
            if variants:
                values[locale][key] = variants
    return Normalized(source_locale=locale, values=values)
