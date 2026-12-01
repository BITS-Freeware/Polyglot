"""Command-line interface for Polyglot."""

from __future__ import annotations

import argparse
import sys

from polyglot import __version__
from polyglot.lint import LintInputError, lint, load, load_config, load_glossary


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


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.command == "lint":
        return _run_lint(args)
    parser.print_help()
    return 0


if __name__ == "__main__":
    sys.exit(main())
