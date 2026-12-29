# Status

- **Current milestone:** none open. M0 to M7 are done, and 0.2.0 is released.
- **Last done:** a full review for 0.2.0 (see 0.2.0 in `CHANGELOG.md` and `docs/decisions/0006`). The file readers, the checks, and `translate` were rewritten against real file formats.
- **Next step:** none open.
- **Blocked on:** nothing.

## Notes

- `tests/fixtures/corpus.xcstrings` is in the layout that Xcode writes; a test checks that the writer gives the same bytes.
- Expected values in `tests/test_strings.py` come from Foundation, not from this parser.
- `src/polyglot/cldr_data.py` is generated; run `tools/update_cldr.py` for a new CLDR version.

## Needs the Maintainer

- Decide whether to publish on PyPI, where the name `polyglot` belongs to another project.

## Log

- 2026-12-23: review for 0.2.0: readers, checks, plural rules, and `translate` rewritten; mypy and Python 3.12 to 3.14 in CI (357 tests). Older entries are in `docs/LOG.md`.
- 2026-12-23: version 0.2.0.
- 2026-12-24: releases come from a workflow once CI passes on `main`.
- 2026-12-24: the README lists the web pages to keep current with each release.
- 2026-12-29: the working guide says which cryptography may be added.
