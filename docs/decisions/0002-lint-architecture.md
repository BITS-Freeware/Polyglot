# 0002 — Lint architecture and input model

Partly superseded by [0006](0006-read-files-as-apple-does.md).

## Context

M2 requires linting string files across seven checks (missing/stale,
placeholders, CLDR plurals, markup, whitespace, length limits, glossary)
with text and JSON output and a nonzero exit on errors. The four formats
(`.xcstrings`, `.strings`, `.stringsdict`, flat JSON) have different shapes,
and the checks must not depend on any single format.

## Decision

- **Normalized model.** Every format is reduced to one shape:
  `locale -> key -> variant label -> value`. The empty label `""` is the base
  string; other labels name a variation such as `plural:one` or `device:iphone`.
  The lint engine only sees this shape.
- **Input model.** A single `.xcstrings` file is the canonical multi-locale
  input (source language and all localizations come from the file). Any other
  format is one locale per file, where the locale is the filename stem
  (`fr.strings` -> `fr`). The source locale is `--source` if given, else the
  file's `sourceLanguage`, else `en`.
- **Severity and exit code.** `error` (missing key, placeholder mismatch,
  missing plural category, unbalanced markup, dropped glossary term) drives a
  nonzero exit; `warning` (stale key, extra plural category, whitespace,
  length over limit) does not.
- **Placeholder matching is exact and ordered.** A translation must contain
  the same placeholders in the same order. A `%` preceded by a digit is a
  literal percent (e.g. `100% sure`), not a placeholder.
- **Markup check is balance-only.** We check even counts of `**` and backticks
  and balanced `[ ]` link markers (each `[label]` followed by `(target)`).
  Single `*` is not checked to avoid false positives with bullet points.
- **CLDR plural table is a reference set.** A hand-maintained table of required
  categories per language; unknown locales fall back to `{"other"}`.
- **Config is TOML.** `[limits]` (per-key and `default`) and `[[glossary]]`
  (term + optional per-locale renderings) are loaded via `--config`.

## Consequences

- Checks are unit-testable in isolation against the normalized model, which
  keeps the test suite small and format-agnostic.
- The CLDR table must be kept current; a wrong entry silently changes which
  plural categories are required.
- The balance-only markup check will not catch every malformed translation,
  but it avoids the false positives a stricter parser would produce.
