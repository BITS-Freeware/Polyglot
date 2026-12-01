"""Tests for the polyglot CLI."""

from polyglot import __version__
from polyglot.cli import build_parser, main


def test_version_matches_package() -> None:
    assert __version__ == "0.1.0"


def test_main_with_no_arguments_returns_zero() -> None:
    assert main([]) == 0


def test_parser_reports_version() -> None:
    parser = build_parser()
    try:
        parser.parse_args(["--version"])
    except SystemExit as exc:
        assert exc.code == 0
    else:
        raise AssertionError("--version should exit")
