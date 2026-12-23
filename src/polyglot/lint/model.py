"""Normalized view of string files for the lint engine.

Every format is reduced to the same shape: for each locale and key, the
strings by label (see :mod:`polyglot.labels`). The checks only see this
shape, so they don't depend on any file format.
"""

from __future__ import annotations

from collections.abc import Iterable, Iterator
from dataclasses import dataclass, field

from polyglot import labels
from polyglot.flat_json import FlatJson
from polyglot.strings import StringsFile
from polyglot.stringsdict import StringsDict
from polyglot.xcstrings import Xcstrings

# name -> (argument number, or None for the order in the text; conversion)
Variables = dict[str, tuple[int | None, str]]


@dataclass
class Normalized:
    """A set of strings across locales and variants."""

    source_locale: str
    # locale -> key -> label -> value
    values: dict[str, dict[str, dict[str, str]]] = field(default_factory=dict)
    # locale -> key -> the variables that its strings name as %#@name@
    variables: dict[str, dict[str, Variables]] = field(default_factory=dict)
    # key -> comment for translators
    comments: dict[str, str] = field(default_factory=dict)
    # (locale, key) of strings that a person marked for review
    marked: set[tuple[str, str]] = field(default_factory=set)
    # keys that the code no longer uses; they have no values here
    unused: list[str] = field(default_factory=list)
    # (locale, key) with more than one entry in the file
    duplicates: list[tuple[str, str]] = field(default_factory=list)

    def locales(self) -> list[str]:
        """Every locale, in order."""
        return list(self.values)

    def targets(self) -> list[str]:
        """Every locale but the source."""
        return [name for name in self.values if name != self.source_locale]

    def keys(self) -> list[str]:
        """Keys with a text in the source locale, in order."""
        source = self.values.get(self.source_locale, {})
        return [key for key in source if self.filled(self.source_locale, key)]

    def __iter__(self) -> Iterator[str]:
        return iter(self.keys())

    def variants(self, locale: str, key: str) -> dict[str, str]:
        """Label -> value for one key in one locale."""
        return self.values.get(locale, {}).get(key, {})

    def filled(self, locale: str, key: str) -> dict[str, str]:
        """The variants that have a text."""
        items = self.variants(locale, key).items()
        return {label: value for label, value in items if value.strip()}

    def value(self, locale: str, key: str, label: str = "") -> str | None:
        """A single value by locale, key, and label."""
        return self.variants(locale, key).get(label)

    def text(self, locale: str, key: str) -> str:
        """The value that stands for a key: the string or its main variant."""
        variants = self.variants(locale, key)
        label = labels.counterpart("", variants)
        return variants[label] if label is not None else ""

    def variables_of(self, locale: str, key: str) -> Variables:
        """The variables of a key in a locale."""
        return self.variables.get(locale, {}).get(key, {})

    def variables_for(self, locale: str, key: str, names: Iterable[str]) -> Variables:
        """The variables of a key once it has the variants ``names`` too.

        Those that the locale lacks come from the source.
        """
        used = {n for name in names for g, n in labels.split(name) if g == "sub"}
        source = self.variables_of(self.source_locale, key)
        added = {name: source[name] for name in source if name in used}
        return {**added, **self.variables_of(locale, key)}

    def pairs(self) -> Iterator[Pair]:
        """Every translated string with the source string it translates."""
        for key in self:
            source = self.filled(self.source_locale, key)
            for locale in self.targets():
                for label, value in self.filled(locale, key).items():
                    like = labels.counterpart(label, source)
                    if like is not None:
                        yield Pair(key, locale, label, value, source[like], like)


@dataclass(frozen=True)
class Pair:
    """A translated string and its source."""

    key: str
    locale: str
    label: str
    value: str
    source: str
    source_label: str


def from_xcstrings(xc: Xcstrings, source: str | None = None) -> Normalized:
    """Normalize a catalog.

    Keys marked "Don't translate" are left out, and so are sets of phrases.
    """
    source = source or xc.source_language()
    out = Normalized(source_locale=source, values={source: {}})
    for key in xc:
        if not xc.is_translatable(key) or xc.has_string_set(key):
            continue
        if xc.is_stale(key):
            out.unused.append(key)
            continue
        if comment := xc.comment(key):
            out.comments[key] = comment
        if source == xc.source_language():
            out.values[source][key] = {"": key}
        for locale in xc.entry(key).get("localizations", {}):
            units = xc.units(key, locale)
            # Xcode adds a "new" unit where a translation is still to come.
            values = {
                label: unit.value
                for label, unit in units.items()
                if locale == source or unit.state != "new"
            }
            if not values:
                continue
            out.values.setdefault(locale, {})[key] = values
            if any(unit.state == "needs_review" for unit in units.values()):
                out.marked.add((locale, key))
            if variables := xc.variables(key, locale):
                out.variables.setdefault(locale, {})[key] = variables
    return out


def from_strings(sf: StringsFile, locale: str) -> Normalized:
    """Normalize a .strings file (one locale)."""
    out = Normalized(source_locale=locale, values={locale: {}})
    for entry in sf.entries:
        out.values[locale][entry.key] = {"": entry.value}
        if entry.comment and entry.comment != "No comment provided by engineer.":
            out.comments[entry.key] = entry.comment
    out.duplicates = [(locale, key) for key in sf.duplicates()]
    return out


def from_flat_json(fj: FlatJson, locale: str) -> Normalized:
    """Normalize a flat JSON file (one locale)."""
    values = {key: {"": value} for key, value in fj.data.items()}
    return Normalized(source_locale=locale, values={locale: values})


def from_stringsdict(sd: StringsDict, locale: str) -> Normalized:
    """Normalize a .stringsdict file (one locale)."""
    out = Normalized(source_locale=locale, values={locale: {}})
    for key in sd.data:
        out.values[locale][key] = sd.variants(key)
        if variables := sd.variables(key):
            out.variables.setdefault(locale, {})[key] = variables
    return out
