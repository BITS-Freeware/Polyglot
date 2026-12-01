"""Translation orchestrator (M4).

Ties the pieces together: takes a normalized string set, translates each
target locale via the client (reusing the translation memory and masking
placeholders before sending), then applies a lint gate. Any key whose
translation fails lint (an error-severity issue) is marked ``needs_review``
instead of being written as if it were clean.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from polyglot.lint.config import Config
from polyglot.lint.engine import run_checks
from polyglot.lint.model import Normalized
from polyglot.memory import TranslationMemory
from polyglot.translate.client import Client
from polyglot.translate.mask import mask, unmask


@dataclass
class TranslationResult:
    """The translated set plus the keys that need human review."""

    normalized: Normalized
    # locale -> set of keys flagged needs_review
    needs_review: dict[str, set[str]] = field(default_factory=dict)
    from_memory: int = 0
    from_model: int = 0


def translate_normalized(
    normalized: Normalized,
    client: Client,
    memory: TranslationMemory,
    target_locales: list[str],
    config: Config | None = None,
) -> TranslationResult:
    """Translate every target locale that is missing or empty.

    For each (target locale, key, variant): reuse the translation memory when
    possible, otherwise mask the source, batch it through the client, and
    unmask. After translating, the full lint runs over the result and any key
    with an error-severity issue in a target locale is flagged
    ``needs_review``.
    """
    source_locale = normalized.source_locale
    out = Normalized(
        source_locale=source_locale,
        values={
            loc: {k: dict(v) for k, v in vals.items()}
            for loc, vals in normalized.values.items()
        },
    )
    result = TranslationResult(normalized=out)

    for target in target_locales:
        if target == source_locale:
            continue
        out.values.setdefault(target, {})
        todo: list[tuple[str, str]] = []
        for key in normalized:
            src_variants = normalized.values.get(source_locale, {}).get(key, {})
            tgt_variants = out.values[target].setdefault(key, {})
            for label in src_variants:
                if label in tgt_variants and tgt_variants[label]:
                    continue
                todo.append((key, label))
        if not todo:
            continue

        model_items: list[tuple[str, str, str, list[str]]] = []
        for key, label in todo:
            source_value = normalized.values[source_locale][key][label]
            hit = memory.lookup(source_locale, source_value, target)
            if hit is not None:
                out.values[target][key][label] = hit
                result.from_memory += 1
                continue
            masked, placeholders = mask(source_value)
            model_items.append((key, label, masked, placeholders))

        if model_items:
            masked_strings = [item[2] for item in model_items]
            translations = client.translate(source_locale, target, masked_strings)
            if len(translations) != len(model_items):
                raise ValueError("client returned the wrong number of translations")
            for (key, label, _masked, placeholders), raw in zip(
                model_items, translations, strict=True
            ):
                source_value = normalized.values[source_locale][key][label]
                translated = unmask(raw, placeholders)
                out.values[target][key][label] = translated
                result.from_model += 1
                memory.store(source_locale, source_value, target, translated)

    # Lint gate: flag any target-locale key with an error-severity issue.
    issues = run_checks(out, config or Config())
    for issue in issues:
        if issue.severity == "error" and issue.locale in target_locales:
            result.needs_review.setdefault(issue.locale, set()).add(issue.key)

    return result
