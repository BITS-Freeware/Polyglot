"""Command-line interface for Polyglot."""

from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from collections.abc import Callable
from dataclasses import asdict
from typing import Any

from polyglot import __version__, locales, review, tables
from polyglot.errors import InputError
from polyglot.lint import (
    Config,
    Issue,
    has_errors,
    load_config,
    load_glossary,
    render_json,
    render_text,
    run_checks,
)
from polyglot.memory import TranslationMemory
from polyglot.tables import Table
from polyglot.translate.client import Client, TranslationError
from polyglot.translate.orchestrator import Result, Translator


def build_parser() -> argparse.ArgumentParser:
    """The parser for every subcommand."""
    parser = argparse.ArgumentParser(
        prog="polyglot",
        description="Lint and machine-translate app string files safely.",
    )
    parser.add_argument(
        "--version", action="version", version=f"polyglot {__version__}"
    )
    commands = parser.add_subparsers(dest="command", required=True)

    shared = argparse.ArgumentParser(add_help=False)
    shared.add_argument(
        "paths",
        nargs="+",
        help="String files (.xcstrings, .strings, .stringsdict, .json); "
        "LOCALE=PATH names the locale of a file whose path doesn't.",
    )
    shared.add_argument(
        "--source",
        help="Source locale (default: a catalog's sourceLanguage, else en).",
    )
    shared.add_argument(
        "--config", help="TOML config with [limits] and [[glossary]] tables."
    )
    shared.add_argument(
        "--glossary", help="TOML file of [[glossary]] tables, added to --config's."
    )
    shared.add_argument(
        "--json", action="store_true", help="Print JSON instead of text."
    )

    def command(name: str, text: str, run: Callable) -> argparse.ArgumentParser:
        sub = commands.add_parser(name, help=text, description=text, parents=[shared])
        sub.set_defaults(run=run)
        return sub

    command("lint", "Check string files and report issues.", _run_lint)
    translate = command(
        "translate",
        "Translate missing strings and save them in the files.",
        _run_translate,
    )
    translate.add_argument(
        "--target",
        action="append",
        required=True,
        help="Target locale (repeatable; e.g. --target fr --target de).",
    )
    translate.add_argument(
        "--memory", help="Translation memory JSON file (reused and updated)."
    )
    translate.add_argument(
        "--dry-run", action="store_true", help="Translate and check, but save nothing."
    )
    command("report", "Summarize translation coverage per language.", _run_report)
    diff = command("diff", "Show each string next to its translation.", _run_diff)
    diff.add_argument("--target", required=True, help="Target locale to compare.")
    return parser


def _config(args: argparse.Namespace) -> Config:
    config = load_config(args.config)
    if args.glossary:
        config.glossary += load_glossary(args.glossary)
    return config


def _print_json(value: Any) -> None:
    print(json.dumps(value, indent=2, ensure_ascii=False))


def _source_path(table: Table) -> str:
    return table.path_for(table.normalized.source_locale)


def _run_lint(args: argparse.Namespace) -> int:
    config = _config(args)
    issues: list[Issue] = []
    for table in tables.load(args.paths, args.source):
        for issue in run_checks(table.normalized, config):
            issue.file = table.path_for(issue.locale)
            issues.append(issue)
    print(render_json(issues) if args.json else render_text(issues), end="")
    return 1 if has_errors(issues) else 0


def _run_translate(args: argparse.Namespace) -> int:
    config = _config(args)
    loaded = tables.load(args.paths, args.source)
    targets = list(
        {locales.canonical(locales.check(t)): t for t in args.target}.values()
    )
    memory = TranslationMemory.load(args.memory) if args.memory else TranslationMemory()
    translator = Translator(Client.from_env(), memory, config)
    result = translator.result
    written: list[str] = []
    try:
        for table in loaded:
            for target in targets:
                translator.translate(table, target)
    except TranslationError as exc:
        result.error = str(exc)
    finally:
        # Keep what is done when a later request fails.
        if not args.dry_run:
            written = [str(path) for table in loaded for path in table.save()]
            if args.memory:
                memory.save(args.memory)
    if args.json:
        _print_json({**asdict(result), "written": written})
    else:
        _print_result(result, written)
    if result.error:
        print(f"polyglot: {result.error}", file=sys.stderr)
        return 1
    return 0


def _print_result(result: Result, written: list[str]) -> None:
    counts: dict[str, Counter[str]] = {}
    for outcome in result.outcomes:
        counts.setdefault(outcome.locale, Counter())[outcome.status] += 1
    for locale, by_status in counts.items():
        done, left = by_status["translated"], by_status["needs_review"]
        print(
            f"{locale}: {done} translated" + (f", {left} needs_review" if left else "")
        )
        for outcome in result.outcomes:
            if outcome.locale == locale and outcome.status == "needs_review":
                print(f"  needs_review: {outcome.key}")
                for value in outcome.values.values():
                    print(f"    not saved: {value}")
                for problem in outcome.problems:
                    print(f"    problem: {problem}")
    if not counts and not result.error:
        print("Nothing to translate.")
    for path in written:
        print(f"wrote {path}")


def _run_report(args: argparse.Namespace) -> int:
    config = _config(args)
    rows = []
    for table in tables.load(args.paths, args.source):
        for locale, counts in sorted(review.report(table.normalized, config).items()):
            rows.append({"file": table.path_for(locale), "locale": locale, **counts})
    if args.json:
        _print_json(rows)
        return 0
    if not rows:
        print("no target locales found")
    several = (
        len({row["file"] for row in rows if row["locale"] == rows[0]["locale"]}) > 1
    )
    for row in rows:
        where = f"{row['file']}: " if several else ""
        print(
            f"{where}{row['locale']}: {row['translated']}/{row['total']} translated "
            f"({row['coverage']}%), "
            f"{row['needs_review']} needs_review, {row['missing']} missing"
        )
    return 0


def _run_diff(args: argparse.Namespace) -> int:
    config = _config(args)
    locales.check(args.target)
    rows = []
    for table in tables.load(args.paths, args.source):
        n = table.normalized
        target = locales.match(args.target, n.locales()) or args.target
        for row in review.diff(n, target, config):
            rows.append({"file": table.path_for(target), **row})
            if not args.json:
                _print_row(row, n.source_locale, target)
    if args.json:
        _print_json(rows)
    return 0


def _print_row(row: dict[str, Any], source: str, target: str) -> None:
    print(f"{row['status']}: {row['key']}")
    plain = [{"variant": "", "source": row["source"], "target": row["target"]}]
    for variant in row["variants"] or plain:
        name = f" ({variant['variant']})" if variant["variant"] else ""
        print(f"  {source}{name}: {variant['source']}")
        print(f"  {target}{name}: {variant['target']}")


def main(argv: list[str] | None = None) -> int:
    """Run the command line; return the exit code."""
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            # A file can hold text that the terminal's encoding lacks.
            stream.reconfigure(errors="backslashreplace")
    args = build_parser().parse_args(argv)
    try:
        return args.run(args)
    except InputError as exc:
        print(f"polyglot: {exc}", file=sys.stderr)
        return 2
    except BrokenPipeError:
        sys.stderr.close()  # the reader left, as `| head` does
        return 1
    except OSError as exc:
        where = f"{exc.filename}: " if exc.filename else ""
        print(f"polyglot: {where}{exc.strerror or exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
