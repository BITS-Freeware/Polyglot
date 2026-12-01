# Polyglot

A command-line tool that checks and translates app string files: Apple String Catalogs (`.xcstrings`), `.strings` and `.stringsdict`, and flat JSON. It keeps placeholders, plural forms and markup intact, holds every language to a glossary, and translates through any OpenAI-compatible endpoint.

## Install

Requires Python 3.12 or newer.

```sh
pip install .
```

Verify:

```sh
polyglot --version
```

## Supported formats

| Format | Extension | Notes |
| --- | --- | --- |
| String Catalog | `.xcstrings` | Keys, comments, states, plural and device variations; round-trips losslessly |
| Legacy strings | `.strings` | UTF-8 and UTF-16 |
| String dictionary | `.stringsdict` | Format specifiers per key |
| Flat JSON | `.json` | `key -> value` maps |

## Lint

```sh
polyglot lint Sources/Localizable.xcstrings
polyglot lint --source en --json Sources/Localizable.xcstrings
```

Checks per target language: missing or stale translations, placeholder mismatches (`%@`, `%1$d`, `%lld`, `{name}`), plural categories required by CLDR for that language, markup and Markdown balance, leading/trailing whitespace, per-key length limits, and glossary terms.

Output is text by default, or JSON with `--json`. Exit codes: `0` clean, `1` errors found, `2` bad input (unreadable file, bad flags).

## Translate

```sh
polyglot translate --target fr --target de Sources/Localizable.xcstrings
```

Translation needs an OpenAI-compatible endpoint, configured with environment variables:

| Variable | Meaning |
| --- | --- |
| `POLYGLOT_BASE_URL` | Endpoint base URL (e.g. `https://api.example.com/v1`) |
| `POLYGLOT_MODEL` | Model name to request |
| `POLYGLOT_API_KEY` | API key (sent as a Bearer token; may be empty for local servers) |

How it works:

- Strings are sent in small batches (default 40 strings or 6,000 characters, whichever is less) with context: comments, key, neighbors, and glossary terms.
- Placeholders are masked before the model sees them and restored afterwards, so they can never be dropped or mangled.
- Rate-limit responses are retried.
- A translated string that fails lint is never written: it is marked `needs_review` instead.

Options:

- `--target LOCALE` — repeatable; translate to each given locale.
- `--source LOCALE` — source locale (default: the file's `sourceLanguage`, else `en`).
- `--memory FILE` — translation memory (JSON). Past approved translations are reused without calling the model, and new ones are stored for next time.

## Review

After translating, check what happened:

```sh
polyglot report Sources/Localizable.xcstrings            # coverage per language
polyglot diff --target fr Sources/Localizable.xcstrings  # what changed per key
```

`report` summarizes how many keys are translated, `needs_review`, or missing in each language. `diff` shows, per source key, the source value and the target value so a reviewer checks meaning, not mechanics.

## Configuration

`--config FILE` takes a TOML file with two optional tables:

```toml
[limits]
default = 40            # max characters for any key not listed below
"settings.title" = 20   # per-key limit

[[glossary]]
term = "do not translate"
renderings = { fr = "ne pas traduire" }   # optional per-locale rendering
```

`--glossary FILE` takes a standalone glossary (a bare `[[glossary]]` array, or a table with a `glossary` array). If both are given, the glossary file is merged into the config.

## Exit codes

| Code | Meaning |
| --- | --- |
| `0` | Success (lint clean, or translation finished) |
| `1` | Lint errors found, or a translation error |
| `2` | Bad input: unreadable file, missing flags, missing endpoint variables |

## Development

```sh
python3 -m venv .venv
.venv/bin/pip install -e .
.venv/bin/pip install pytest ruff
scripts/check.sh
```

`scripts/check.sh` runs `ruff check`, `ruff format --check` and `pytest` — the same gates CI runs. Tests never call a real model endpoint; they use a fake server.

## License

MIT. See `LICENSE`.
