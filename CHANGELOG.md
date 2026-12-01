# Changelog

All notable changes to Polyglot are listed here. Dates are UTC.

## 0.1.0 — 2026-12-01

First release.

### Added

- Readers and lossless writers for Apple String Catalogs (`.xcstrings`), legacy `.strings` (UTF-8 and UTF-16), `.stringsdict`, and flat JSON.
- `polyglot lint`: missing or stale translations, placeholder mismatches (`%@`, `%1$d`, `%lld`, `{name}`), CLDR plural categories, markup and Markdown balance, leading/trailing whitespace, per-key length limits, and glossary terms. Text and JSON output; exit `0`/`1`/`2`.
- `polyglot translate`: OpenAI-compatible endpoint via `POLYGLOT_BASE_URL`, `POLYGLOT_MODEL`, `POLYGLOT_API_KEY`. Small batches with context, placeholder masking, rate-limit retries, and a lint gate that marks failing strings `needs_review` instead of writing them.
- Glossary support (`glossary.toml`, do-not-translate terms, per-locale renderings) and a JSON translation memory that reuses past approved translations.
- `polyglot report` (coverage per language) and `polyglot diff` (per-key source vs. target).
- Configuration via TOML (`[limits]` and `[[glossary]]` tables).
