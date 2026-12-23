"""The error that every unusable input raises."""

from __future__ import annotations


class InputError(ValueError):
    """A file, a flag, or a setting that Polyglot can't work with.

    The command line prints it as one line and exits with 2.
    """
