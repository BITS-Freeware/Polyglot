# 0006: Read Files as Apple Does, and Save Translations

Supersedes the file model of 0002, the memory format for plurals in 0003, and the lint gate and address of 0004.

## Context

A review compared 0.1.0 with real files. The readers for String Catalogs and `.stringsdict` expected shapes that Xcode doesn't write, so plurals were never checked; the fixtures had the same invented shapes, so the tests passed. `translate` never wrote a file. The `.strings` reader refused much that apps accept, and read some escapes differently.

## Decision

- **Foundation is the reference for `.strings`.** The expected values in `tests/test_strings.py` are what `PropertyListSerialization` returns. On 3,000 random files, both read the same values. Polyglot is stricter in one way: text after which Foundation silently stops reading is an error.
- **Labels are paths.** A variant is `plural:one`, `device:mac/plural:one`, or `sub:files/plural:one`. The checks compare each one with its closest source variant.
- **The plural rules are generated** from CLDR by `tools/update_cldr.py`. A category is required when whole numbers under a million reach it. French "many" and Czech "many" therefore aren't.
- **A failed translation isn't saved.** Xcode ships strings marked `needs_review`, and a wrong placeholder can crash an app, so the text goes into the output and not into the file. All forms of a key are saved together or not at all.
- **The memory holds only approved texts**: those that passed the checks, and those that a person put in the files. A plural form's entry has the category in its target, such as `ru|few`.
- **Redirects are refused**, because `urllib` would send the API key along.

## Consequences

- A run changes files. `--dry-run` and version control are the ways to look first.
- Files in the shape that 0.1.0 expected for plurals no longer have them. No tool is known to write that shape.
- The CLDR data has its own license, in `licenses/UNICODE.txt`.
