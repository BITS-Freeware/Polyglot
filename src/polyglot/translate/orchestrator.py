"""Translate a table: find what's missing, ask, check, and save.

Each string comes from the translation memory when it's there, and from the
model otherwise. A key's new strings are then checked together. They go into
the table, and into the memory, only without errors; otherwise the key is
reported as ``needs_review`` with what the model wrote, and the file stays
as it was.
"""

from __future__ import annotations

from collections.abc import Iterable, Iterator
from dataclasses import dataclass, field
from typing import Any

from polyglot import labels
from polyglot.cldr import plurals
from polyglot.lint.config import Config
from polyglot.lint.engine import run_checks
from polyglot.lint.glossary import terms_in
from polyglot.lint.model import Normalized
from polyglot.memory import TranslationMemory
from polyglot.tables import Table
from polyglot.translate import prompt
from polyglot.translate.client import Client, TranslationError
from polyglot.translate.mask import mask, unmask
from polyglot.translate.prompt import Item

# Single strings in a row without a usable answer, before giving up.
MAX_BAD_ANSWERS = 3


@dataclass
class Outcome:
    """What happened to one key in one locale."""

    key: str
    locale: str
    file: str
    # "translated" (saved) or "needs_review" (not saved)
    status: str
    values: dict[str, str]
    problems: list[str] = field(default_factory=list)


@dataclass
class Result:
    """What a run did. ``error`` is set when it had to stop early."""

    outcomes: list[Outcome] = field(default_factory=list)
    from_memory: int = 0
    from_model: int = 0
    error: str = ""


class Translator:
    """Translates tables with one model, memory, and config."""

    def __init__(
        self, client: Client, memory: TranslationMemory, config: Config | None = None
    ) -> None:
        self.client = client
        self.memory = memory
        self.config = config or Config()
        self.result = Result()
        self._bad_answers = 0

    def translate(self, table: Table, target: str) -> None:
        """Translate the strings that ``target`` lacks."""
        n = table.normalized
        locale = table.add_locale(target)
        if locale == n.source_locale:
            return
        self._learn(n, locale)
        todo: dict[str, list[Item]] = {}
        previous = ""
        for key in n:
            items = [
                self._item(n, key, locale, label) for label in _wanted(n, key, locale)
            ]
            for item in items:
                if previous:
                    item.context["previous"] = previous
            if items and not self._from_memory(table, key, locale, items):
                todo[key] = items
            previous = n.text(n.source_locale, key)
        self._from_model(table, locale, todo)

    def _learn(self, n: Normalized, locale: str) -> None:
        """Remember the good translations that the files already have."""
        flagged = set(n.marked)
        for issue in run_checks(n, self.config):
            if issue.severity == "error":
                flagged.add((issue.locale, issue.key))
        for pair in n.pairs():
            if pair.locale == locale and (locale, pair.key) not in flagged:
                self.memory.store(
                    n.source_locale, pair.source, locale, pair.value, pair.label
                )

    def _item(self, n: Normalized, key: str, locale: str, label: str) -> Item:
        source = _source_text(n, key, locale, label)
        masked, placeholders = mask(source)
        context: dict[str, Any] = {}
        if key != source:
            context["key"] = key
        if comment := n.comments.get(key):
            context["comment"] = comment
        if limit := self.config.limit_for(key):
            context["max_length"] = limit
        if category := labels.category(label):
            numbers = plurals(locale).integers.get(category, "")
            if category == "zero" and not numbers:
                numbers = "0"
            numbers = numbers.replace("~", "-") or "fractions"
            context["form"] = f"{category}: {numbers}"
        if terms := terms_in(source, self.config):
            context["terms"] = {term.term: term.required(locale) for term in terms}
        return Item(key, label, source, masked, placeholders, context)

    def _from_memory(
        self, table: Table, key: str, locale: str, items: list[Item]
    ) -> bool:
        source_locale = table.normalized.source_locale
        values = {}
        for item in items:
            if not any(ch.isalpha() for ch in item.masked):
                values[item.label] = item.source  # nothing to translate
                continue
            hit = self.memory.lookup(source_locale, item.source, locale, item.label)
            if hit is None:
                return False
            values[item.label] = hit
        if self._problems(table.normalized, key, locale, values):
            return False  # the source, the glossary, or a rule changed since
        self._accept(table, key, locale, values)
        self.result.from_memory += len(values)
        return True

    def _from_model(
        self, table: Table, locale: str, todo: dict[str, list[Item]]
    ) -> None:
        source_locale = table.normalized.source_locale
        waiting = {key: len(items) for key, items in todo.items()}
        answers: dict[str, dict[str, str]] = {key: {} for key in todo}
        every = [item for items in todo.values() for item in items]
        for batch in prompt.batches(every):
            for item, text in self._ask(source_locale, locale, batch):
                waiting[item.key] -= 1
                if text is not None:
                    answers[item.key][item.label] = unmask(text, item.placeholders)
                    self.result.from_model += 1
                if not waiting[item.key]:
                    self._finish(table, locale, todo[item.key], answers.pop(item.key))

    def _ask(
        self, source: str, target: str, batch: list[Item]
    ) -> Iterator[tuple[Item, str | None]]:
        """Each item with its translation; None if the model gives none."""
        try:
            answer = self.client.complete(*prompt.build(source, target, batch))
            texts = prompt.read(answer, len(batch))
        except prompt.BadAnswer as exc:
            if len(batch) > 1:
                # A shorter list is easier to get right.
                half = len(batch) // 2
                yield from self._ask(source, target, batch[:half])
                yield from self._ask(source, target, batch[half:])
                return
            self._bad_answers += 1
            if self._bad_answers >= MAX_BAD_ANSWERS:
                raise TranslationError(
                    f"the model's answers can't be used: {exc}"
                ) from exc
            yield batch[0], None
            return
        self._bad_answers = 0
        yield from zip(batch, texts, strict=True)

    def _finish(
        self, table: Table, locale: str, items: list[Item], values: dict[str, str]
    ) -> None:
        key = items[0].key
        problems = ["the model gave no usable answer"]
        if len(values) == len(items):
            problems = self._problems(table.normalized, key, locale, values)
        if problems:
            self._record(table, key, locale, "needs_review", values, problems)
            return
        self._accept(table, key, locale, values)
        for item in items:
            self.memory.store(
                table.normalized.source_locale,
                item.source,
                locale,
                values[item.label],
                item.label,
            )

    def _accept(
        self, table: Table, key: str, locale: str, values: dict[str, str]
    ) -> None:
        table.put(locale, key, values)
        self._record(table, key, locale, "translated", values, [])

    def _record(
        self,
        table: Table,
        key: str,
        locale: str,
        status: str,
        values: dict[str, str],
        problems: list[str],
    ) -> None:
        file = table.path_for(locale)
        self.result.outcomes.append(
            Outcome(key, locale, file, status, values, problems)
        )

    def _problems(
        self, n: Normalized, key: str, locale: str, values: dict[str, str]
    ) -> list[str]:
        """The errors that a key would have with these values."""
        source = n.source_locale
        kept = n.filled(locale, key)
        trial = Normalized(
            source_locale=source,
            values={
                source: {key: n.variants(source, key)},
                locale: {key: {**kept, **values}},
            },
            variables={
                source: {key: n.variables_of(source, key)},
                locale: {key: n.variables_for(locale, key, values)},
            },
        )
        return [
            f"{issue.variant}: {issue.message}" if issue.variant else issue.message
            for issue in run_checks(trial, self.config)
            if issue.severity == "error" and issue.locale == locale
        ]


def _wanted(n: Normalized, key: str, locale: str) -> list[str]:
    """The labels that a key still needs in a locale.

    They are those of the source, with the plural categories of the target.
    """
    source = n.filled(n.source_locale, key)
    have = n.filled(locale, key)
    wanted: dict[str, None] = {}
    for label in source:
        category = labels.category(label)
        if category is None:
            wanted[label] = None
            continue
        for name in plurals(locale).required:
            wanted[labels.with_category(label, name)] = None
        if category == "zero":
            wanted[label] = None
    if set(have) == {""} and not any(label.startswith("sub:") for label in source):
        # One string does for every device, but not for every number.
        if plurals(locale).required == ["other"] or not labels.plural_groups(source):
            return []
    elif not _shapes(have) <= _shapes(wanted):
        return []  # a person chose other variations here
    return [label for label in wanted if label not in have]


def _shapes(names: Iterable[str]) -> set[str]:
    return {labels.with_category(name, "other") for name in names}


def _source_text(n: Normalized, key: str, locale: str, label: str) -> str:
    """The source string to translate for a label.

    English "one" can say "One file". It only serves a form for that one
    number, not one that is also for 21.
    """
    source = n.filled(n.source_locale, key)
    category = labels.category(label)
    if category and not plurals(locale).is_one_number(category):
        label = labels.with_category(label, "other")
    found = labels.counterpart(label, source)
    assert found is not None
    return source[found]
