# Polyglot

A command-line tool that checks and translates app string files: Apple String Catalogs (`.xcstrings`), `.strings` and `.stringsdict`, and flat JSON. It keeps placeholders, plural forms, and markup intact, holds every language to a glossary, and translates through any OpenAI-compatible endpoint in small batches. A translation that fails a check is never saved, so a person reviews meaning, not mechanics.

## Install

Polyglot needs Python 3.12 or newer, and nothing else. In a copy of this repository:

```sh
pip install .
polyglot --version
```

## Supported Formats

| Format | Extension | Notes |
| --- | --- | --- |
| String Catalog | `.xcstrings` | Plural and device variations, substitutions, comments, and states |
| Legacy strings | `.strings` | Everything that Foundation's own parser reads, in UTF-8 and UTF-16 |
| String dictionary | `.stringsdict` | Plural, device, and width rules |
| Flat JSON | `.json` | `key -> string` |

A file that isn't changed stays the same byte for byte. In a changed file, only the changed strings differ, except that a `.stringsdict` is written anew without its XML comments. A key marked "Don't translate" is left alone, and so are the phrases of App Shortcuts.

A catalog has every language. In the other formats, each language has its own file, and the path says which:

```
fr.lproj/Localizable.strings
fr.json, app.fr.json, or fr/app.json
fr=some/other/path.json          (on the command line, for any other path)
```

Files that differ only in the language are checked together. The source language is `--source`, or the catalog's own, or else `en`.

## Lint

```sh
polyglot lint Localizable.xcstrings
polyglot lint --config polyglot.toml en.lproj/*.strings fr.lproj/*.strings
```

| Check | Error | Warning |
| --- | --- | --- |
| `missing`, `stale`, `duplicate` | The language lacks a key | The key is no longer used, or is there twice |
| `placeholder` | An argument is missing, extra, or of another type; a `%` that must be `%%` | An integer of another width; a plural form such as French "one", for 0 and 1, without its number |
| `plural` | A plural form that whole numbers need, by [CLDR](https://cldr.unicode.org) | A form that the language doesn't have |
| `markup` | A link or an HTML tag is missing, extra, or broken; a `**` or a backtick without its partner | More or fewer bold or code spans |
| `whitespace` | | Other spaces at the start or end than the source |
| `length` | | Longer than the limit for the key |
| `glossary` | A term without its required rendering | |

Placeholders are `%@`, `%1$lld`, and the other format specifiers, `%#@name@`, `%arg`, and names such as `{name}`, `{{name}}`, and `${name}`. Their order may change when they have numbers. A form for one number only, such as English "one", may leave the number out ("One file").

`--json` prints a list of objects with `check`, `severity`, `key`, `locale`, `message`, `variant` (such as `plural:one`), and `file`.

## Translate

```sh
export POLYGLOT_BASE_URL=https://api.example.com/v1
export POLYGLOT_MODEL=some-model
export POLYGLOT_API_KEY=...

polyglot translate --target fr --target pt-BR Localizable.xcstrings
polyglot translate --target fr en.lproj/Localizable.strings
```

This translates what each target language lacks and saves it in the files. A language without a file gets one next to the source's.

| Variable | Meaning |
| --- | --- |
| `POLYGLOT_BASE_URL` | The endpoint; requests go to `/chat/completions` under it |
| `POLYGLOT_MODEL` | The model to ask for |
| `POLYGLOT_API_KEY` | Sent as a Bearer token; leave it out for a server without one |

- A request has at most 40 strings or 6,000 characters. With each string go its key, its comment, the string before it, its glossary terms, and its length limit.
- Every plural form that the target language needs is asked for by name, with the numbers that it is for.
- The model sees tokens in place of placeholders. When it changes their order, they get numbers (`%2$@`).
- A string with a lint error isn't saved. It is listed as `needs_review`, with the text and the problem, and a second run asks for it again. Strings that a person wrote are never changed.
- Too many requests, server errors, and lost connections are tried again. If the endpoint fails for good, what is done so far is saved.

Options:

- `--memory FILE`: a translation memory (JSON). Texts in it are used without asking the model, and new translations and those already in your files are added to it.
- `--dry-run`: translate and check, but save nothing.
- `--json`: print what happened to each string.

## Review

```sh
polyglot report Localizable.xcstrings              # coverage per language
polyglot diff --target fr Localizable.xcstrings    # each string and its translation
```

Both use the same three states: `translated`, `needs_review` (it has a lint error, or a person marked it for review in the catalog), and `missing`.

## Configuration

`--config FILE` takes a TOML file with two optional tables:

```toml
[limits]
default = 40            # characters, for any key not listed below
"settings.title" = 20

[[glossary]]
term = "Polyglot"       # stays as it is in every language

[[glossary]]
term = "account"
renderings = { fr = "compte", "pt-BR" = "conta" }
```

A term counts where the source has it as a word of its own. Its rendering must then be in the translation, in any case and with any ending. `--glossary FILE` takes `[[glossary]]` tables from a file of their own, and adds them to the config's.

## Exit Codes

| Code | Meaning |
| --- | --- |
| `0` | Success: no lint errors, or the translation finished |
| `1` | Lint errors, or the endpoint failed |
| `2` | Bad input: a file, a flag, a setting, or a missing variable |

## Development

```sh
sh scripts/check.sh
```

This makes a virtual environment in `.venv` and runs Ruff, mypy, and pytest, as CI does. The tests never call a real model; they use a fake server on the local machine. `tools/update_cldr.py` updates the plural rules.

## Web Pages

- [Polyglot on bristleconeit.com](https://bristleconeit.com/freeware/polyglot/): what it does, how to install it, and the release notes

## License

MIT; see [LICENSE](LICENSE). The plural rules in `src/polyglot/cldr_data.py` come from Unicode CLDR, under the [Unicode License](licenses/UNICODE.txt).
