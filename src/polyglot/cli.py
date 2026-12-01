"""Command-line interface for Polyglot."""

from __future__ import annotations

import argparse
import json
import sys

from polyglot import __version__
from polyglot.lint import LintInputError, lint, load, load_config, load_glossary
from polyglot.memory import TranslationMemory
from polyglot.review import diff as review_diff
from polyglot.review import report as review_report
from polyglot.translate.client import Client, TranslationError
from polyglot.translate.orchestrator import translate_normalized


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="polyglot",
        description="Lint and machine-translate app string files safely.",
    )
    parser.add_argument(
        "--version", action="version", version=f"polyglot {__version__}"
    )
    subparsers = parser.add_subparsers(dest="command")

    lint_parser = subparsers.add_parser(
        "lint", help="Lint string files and report issues."
    )
    lint_parser.add_argument(
        "paths",
        nargs="+",
        help="String files to lint (.xcstrings, .strings, .stringsdict, .json).",
    )
    lint_parser.add_argument(
        "--source",
        default=None,
        help="Source locale (default: the file's sourceLanguage, else en).",
    )
    lint_parser.add_argument(
        "--config",
        default=None,
        help="TOML config with [limits] and [[glossary]] tables.",
    )
    lint_parser.add_argument(
        "--glossary",
        default=None,
        help="Standalone glossary.toml (merged with --config if both given).",
    )
    lint_parser.add_argument(
        "--json",
        action="store_true",
        help="Print issues as JSON instead of text.",
    )

    translate_parser = subparsers.add_parser(
        "translate", help="Translate string files to target locales."
    )
    translate_parser.add_argument(
        "paths",
        nargs="+",
        help="String files to translate (.xcstrings, .strings, .stringsdict, .json).",
    )
    translate_parser.add_argument(
        "--target",
        action="append",
        default=[],
        help="Target locale (repeatable; e.g. --target fr --target de).",
    )
    translate_parser.add_argument(
        "--source",
        default=None,
        help="Source locale (default: the file's sourceLanguage, else en).",
    )
    translate_parser.add_argument(
        "--memory",
        default=None,
        help="Translation memory JSON file (reused and updated).",
    )
    translate_parser.add_argument(
        "--config",
        default=None,
        help="TOML config with [limits] and [[glossary]] tables.",
    )
    translate_parser.add_argument(
        "--glossary",
        default=None,
        help="Standalone glossary.toml (merged with --config if both given).",
    )
    translate_parser.add_argument(
        "--json",
        action="store_true",
        help="Print the result as JSON instead of text.",
    )

    report_parser = subparsers.add_parser(
        "report", help="Summarize translation coverage per language."
    )
    report_parser.add_argument(
        "paths",
        nargs="+",
        help="String files to report on (.xcstrings, .strings, .stringsdict, .json).",
    )
    report_parser.add_argument(
        "--source",
        default=None,
        help="Source locale (default: the file's sourceLanguage, else en).",
    )
    report_parser.add_argument(
        "--config",
        default=None,
        help="TOML config with [limits] and [[glossary]] tables.",
    )
    report_parser.add_argument(
        "--glossary",
        default=None,
        help="Standalone glossary.toml (merged with --config if both given).",
    )
    report_parser.add_argument(
        "--json",
        action="store_true",
        help="Print the report as JSON instead of text.",
    )

    diff_parser = subparsers.add_parser(
        "diff", help="Show what changed per source key in a target locale."
    )
    diff_parser.add_argument(
        "paths",
        nargs="+",
        help="String files to diff (.xcstrings, .strings, .stringsdict, .json).",
    )
    diff_parser.add_argument(
        "--target",
        required=True,
        help="Target locale to compare against the source.",
    )
    diff_parser.add_argument(
        "--source",
        default=None,
        help="Source locale (default: the file's sourceLanguage, else en).",
    )
    diff_parser.add_argument(
        "--config",
        default=None,
        help="TOML config with [limits] and [[glossary]] tables.",
    )
    diff_parser.add_argument(
        "--glossary",
        default=None,
        help="Standalone glossary.toml (merged with --config if both given).",
    )
    diff_parser.add_argument(
        "--json",
        action="store_true",
        help="Print the diff as JSON instead of text.",
    )
    return parser


def _run_lint(args: argparse.Namespace) -> int:
    config = load_config(args.config)
    if args.glossary:
        config.glossary.extend(load_glossary(args.glossary))
    try:
        normalized = load(args.paths, source=args.source)
    except LintInputError as exc:
        print(f"polyglot: {exc}", file=sys.stderr)
        return 2
    result = lint(normalized, config)
    print(result["json"] if args.json else result["text"], end="")
    return result["exit_code"]


def _run_translate(args: argparse.Namespace) -> int:
    if not args.target:
        print("polyglot: translate requires at least one --target", file=sys.stderr)
        return 2
    config = load_config(args.config)
    if args.glossary:
        config.glossary.extend(load_glossary(args.glossary))
    try:
        normalized = load(args.paths, source=args.source)
    except LintInputError as exc:
        print(f"polyglot: {exc}", file=sys.stderr)
        return 2
    memory = TranslationMemory.load(args.memory) if args.memory else TranslationMemory()
    try:
        client = Client.from_env()
    except TranslationError as exc:
        print(f"polyglot: {exc}", file=sys.stderr)
        return 2
    try:
        result = translate_normalized(normalized, client, memory, args.target, config)
    except TranslationError as exc:
        print(f"polyglot: {exc}", file=sys.stderr)
        return 1
    if args.memory:
        memory.save(args.memory)
    if args.json:
        payload = {
            "translated": {
                loc: {k: v for k, v in vals.items()}
                for loc, vals in result.normalized.values.items()
                if loc in args.target
            },
            "needs_review": {
                loc: sorted(keys) for loc, keys in result.needs_review.items()
            },
            "from_memory": result.from_memory,
            "from_model": result.from_model,
        }
        print(json.dumps(payload, indent=2, ensure_ascii=False, sort_keys=True))
    else:
        for target in args.target:
            flagged = result.needs_review.get(target, set())
            print(f"{target}: {result.from_model + result.from_memory} translated")
            for key in sorted(flagged):
                print(f"  needs_review: {key}")
    return 0


def _run_report(args: argparse.Namespace) -> int:
    config = load_config(args.config)
    if args.glossary:
        config.glossary.extend(load_glossary(args.glossary))
    try:
        normalized = load(args.paths, source=args.source)
    except LintInputError as exc:
        print(f"polyglot: {exc}", file=sys.stderr)
        return 2
    result = review_report(normalized, config)
    if args.json:
        print(json.dumps(result, indent=2, ensure_ascii=False, sort_keys=True))
    else:
        if not result:
            print("no target locales found")
        for locale in sorted(result):
            counts = result[locale]
            print(
                f"{locale}: {counts['translated']}/{counts['total']} translated "
                f"({counts['coverage']}%), "
                f"{counts['needs_review']} needs_review, "
                f"{counts['missing']} missing"
            )
    return 0


def _run_diff(args: argparse.Namespace) -> int:
    config = load_config(args.config)
    if args.glossary:
        config.glossary.extend(load_glossary(args.glossary))
    try:
        normalized = load(args.paths, source=args.source)
    except LintInputError as exc:
        print(f"polyglot: {exc}", file=sys.stderr)
        return 2
    rows = review_diff(normalized, args.target, config)
    if args.json:
        print(json.dumps(rows, indent=2, ensure_ascii=False, sort_keys=True))
    else:
        for row in rows:
            print(f"{row['status']}: {row['key']}")
            print(f"  {normalized.source_locale}: {row['source']}")
            print(f"  {args.target}: {row['target']}")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.command == "lint":
        return _run_lint(args)
    if args.command == "translate":
        return _run_translate(args)
    if args.command == "report":
        return _run_report(args)
    if args.command == "diff":
        return _run_diff(args)
    parser.print_help()
    return 0


if __name__ == "__main__":
    sys.exit(main())
