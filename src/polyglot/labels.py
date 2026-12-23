"""Labels: the names of a string's variants.

A label is a path of ``group:name`` steps separated by ``/``. The empty
label is the string itself. ``plural:one`` is its form for one,
``device:iphone/plural:one`` that form on an iPhone, and
``sub:files/plural:one`` that form of the variable ``files`` in it.
"""

from __future__ import annotations

from collections.abc import Iterator, Mapping

Step = tuple[str, str]


def join(steps: list[Step]) -> str:
    """The label for a list of steps."""
    return "/".join(f"{group}:{_quote(name)}" for group, name in steps)


def split(label: str) -> list[Step]:
    """The steps of a label."""
    steps = []
    for part in label.split("/") if label else []:
        group, _, name = part.partition(":")
        steps.append((group, name.replace("~1", "/").replace("~0", "~")))
    return steps


def _quote(name: str) -> str:
    return name.replace("~", "~0").replace("/", "~1")


def category(label: str) -> str | None:
    """The plural category of a label, if it has one."""
    names = [name for group, name in split(label) if group == "plural"]
    return names[-1] if names else None


def with_category(label: str, name: str) -> str:
    """The same label for another plural category."""
    return join([(g, name if g == "plural" else n) for g, n in split(label)])


def plural_groups(labels: Mapping[str, object]) -> dict[str, set[str]]:
    """The categories of each set of plural forms, by its ``other`` label."""
    groups: dict[str, set[str]] = {}
    for label in labels:
        name = category(label)
        if name is not None:
            groups.setdefault(with_category(label, "other"), set()).add(name)
    return groups


def counterpart(label: str, variants: Mapping[str, str]) -> str | None:
    """The label in ``variants`` that a variant translates.

    It is the same label when there is one, and otherwise the closest: the
    ``other`` form of the same variation, then the string itself. A variable
    (``sub:``) has none unless ``variants`` has the same variable.
    """
    return next(
        (name for name in _candidates(label, variants) if name in variants), None
    )


def _candidates(label: str, variants: Mapping[str, str]) -> Iterator[str]:
    yield label
    steps = split(label)
    others = [(g, "other" if g in ("plural", "device") else n) for g, n in steps]
    yield with_category(label, "other")
    yield join([step for step in steps if step[0] != "plural"])
    yield join([step for step in others if step[0] != "device"])
    yield join(others)
    kept = [step for step in steps if step[0] == "sub"]
    if kept:
        yield from (name for name in variants if set(kept) <= set(split(name)))
        return
    yield ""
    yield "plural:other"
    yield "device:other"
    yield "device:other/plural:other"
    yield from (name for name in variants if not name.startswith("sub:"))
