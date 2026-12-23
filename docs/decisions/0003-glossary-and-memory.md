# 0003 — Glossary file and translation memory format

Partly superseded by [0006](0006-read-files-as-apple-does.md).

## Context

M3 needs a glossary (do-not-translate terms with required renderings per
language) and a translation memory (TM) that reuses past approved
translations. The lint config already supported an inline `[[glossary]]`
array; M3 adds a standalone `glossary.toml` and a TM file.

## Decision

- **Glossary file**: a standalone `glossary.toml` is an array of tables
  (`[[glossary]]`), each with a `term` and a `renderings` map
  (locale -> required rendering). A `--glossary` flag on `polyglot lint`
  loads it and merges it into the config (in addition to any `--config`
  glossary). `load_glossary` also accepts a bare top-level array for
  convenience. A term with no rendering for a locale falls back to the
  term itself (the translation must keep the term verbatim).

- **Translation memory**: a JSON file shaped
  `{source_locale: {source_value: {target_locale: translation}}}`. The
  lookup key is the source value (the English string). `TranslationMemory`
  provides `lookup` / `store` / `load` / `save`; a missing file loads as
  empty. The TM is consumed by the M4 translate step (reuse before calling
  the model, store approved results after).

## Consequences

- The glossary check (M2) now has a first-class file input, not just an
  inline config table.
- The TM is keyed by source value, so a string that is reworded in the
  source will not match its old translation (a fresh translation is
  requested). This is the safe behavior for a lint-gated tool.
- The TM is written with `sort_keys` and `ensure_ascii=False` so files are
  stable and human-readable.
