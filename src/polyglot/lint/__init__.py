"""Lint subpackage: normalized model, checks, engine and loaders."""

from __future__ import annotations

from polyglot.lint.config import Config, load_config, load_glossary
from polyglot.lint.engine import lint, run_checks
from polyglot.lint.issue import Issue, has_errors, render_json, render_text, sort_issues
from polyglot.lint.load import LintInputError, load
from polyglot.lint.model import Normalized

__all__ = [
    "Config",
    "Issue",
    "LintInputError",
    "Normalized",
    "has_errors",
    "lint",
    "load",
    "load_config",
    "load_glossary",
    "render_json",
    "render_text",
    "run_checks",
    "sort_issues",
]
