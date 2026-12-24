# Changelog

All notable changes to Polyglot are listed here. Dates are UTC.

## [Unreleased]

## [0.2.0] - 2026-12-23

### Fixed

- `polyglot translate` saves the translations. It only printed how many there were.
- String Catalogs are read as Xcode writes them. Plural and device variations and substitutions were ignored, and so was every key without a source string of its own. "Don't translate", comments, and the states `new`, `needs_review`, and `stale` now count.
- `.stringsdict` files are read as Foundation does: plural, device, and width rules. No real file had the keys that 0.1.0 looked for.
- `.strings` files are read as Foundation does: several entries on a line, one entry over several, single quotes, keys without quotes, `"key";`, comments anywhere, octal escapes, and `\U` with up to 4 digits. A `\u` escape is an error, because apps show it as a plain `u`.
- The plural rules are those of CLDR 49. The table was wrong for Hebrew, Croatian, Serbian, Bosnian, Latvian, Turkish, and others, and had no entry for locales such as `pt-BR` and `zh-Hans`.
- Placeholders, markup, whitespace, and glossary terms are checked in every plural and device form, not only in plain strings.
- Placeholders may change their order when they have numbers, and `%d` and `%i` are the same. A percent sign that must be `%%` is an error.
- A plural form for several numbers can't leave the number out: Russian "one" is also for 21.
- The markup check compares with the source, so `[OK]` isn't a broken link, and HTML tags are checked. The whitespace check does too, so `"Name: "` is fine.
- Translations go only as far as the target's plural forms need: 4 for Russian, and 1 for Japanese.
- Requests go to `/chat/completions` under `POLYGLOT_BASE_URL`, as the README said. They went to the address itself.
- The model gets the comments, keys, neighbors, glossary terms, and length limits, as the README said.
- The translation memory no longer keeps translations that failed a check, and has one entry per plural form.
- The language of `fr.lproj/Localizable.strings` is `fr`, not `Localizable`, and the source is `en` unless you say otherwise. It was the first file on the command line.
- A broken file, config, or memory ends with one line and exit code 2 instead of a traceback, and a missing source language is an error instead of a clean result.
- A glossary term counts as a word of its own: "app" isn't in "happy".

### Security

- The API key isn't sent on to another address when the endpoint redirects, and only `http` and `https` addresses are used. A target such as `../x` is refused.
- Long strings take linear time in every check.

### Added

- `--dry-run`, `python -m polyglot`, and `LOCALE=PATH` for files whose path has no language.
- A translation in another order gets numbered placeholders (`%2$@`).
- When a batch has an unusable answer, it is split and asked again. Server errors, timeouts, and `Retry-After` are handled, and what is done is saved when the endpoint fails.
- Lint issues name the file and the variant.

### Changed

- JSON output: `lint` rows have `variant` and `file`; `report` and `diff` print a list with a `file` in each row; `translate` prints `outcomes`, `from_memory`, `from_model`, `written`, and `error`.
- A changed JSON file keeps its indentation and line endings.
- Unknown settings in the config are errors.
- Running `polyglot` without a command is an error (exit code 2).

## [0.1.0] - 2026-12-01

First release.

### Added

- Readers and lossless writers for Apple String Catalogs (`.xcstrings`), legacy `.strings` (UTF-8 and UTF-16), `.stringsdict`, and flat JSON.
- `polyglot lint`: missing or stale translations, placeholder mismatches (`%@`, `%1$d`, `%lld`, `{name}`), CLDR plural categories, markup and Markdown balance, leading/trailing whitespace, per-key length limits, and glossary terms. Text and JSON output; exit `0`/`1`/`2`.
- `polyglot translate`: OpenAI-compatible endpoint via `POLYGLOT_BASE_URL`, `POLYGLOT_MODEL`, `POLYGLOT_API_KEY`. Small batches with context, placeholder masking, rate-limit retries, and a lint gate that marks failing strings `needs_review` instead of writing them.
- Glossary support (`glossary.toml`, do-not-translate terms, per-locale renderings) and a JSON translation memory that reuses past approved translations.
- `polyglot report` (coverage per language) and `polyglot diff` (per-key source vs. target).
- Configuration via TOML (`[limits]` and `[[glossary]]` tables).
