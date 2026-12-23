"""Placeholder masking for translation.

Before a string goes to a model, each placeholder becomes a token (``⟦0⟧``,
``⟦1⟧``, ...) that the model has no reason to translate. Afterwards each
token becomes its placeholder again. When the order changed, the arguments
get numbers (``%2$@``), because without them the app fills them in by order.
"""

from __future__ import annotations

import re

from polyglot.lint.placeholders import Placeholder, scan

_TOKEN = re.compile(r"⟦\s*(\d+)\s*⟧")


def mask(text: str) -> tuple[str, list[Placeholder]]:
    """Replace each placeholder, and each text that looks like a token."""
    found = scan(text)
    taken = [
        Placeholder(m.group(), *m.span(), kind="token") for m in _TOKEN.finditer(text)
    ]
    found = sorted([*found, *taken], key=lambda item: item.start)
    out: list[str] = []
    end = 0
    for index, item in enumerate(found):
        out += [text[end : item.start], f"⟦{index}⟧"]
        end = item.end
    out.append(text[end:])
    return "".join(out), found


def unmask(masked: str, placeholders: list[Placeholder]) -> str:
    """Swap the tokens back; one that was never sent stays as it is."""
    used = [int(m[1]) for m in _TOKEN.finditer(masked)]
    texts = [item.text for item in placeholders]
    by_order = [
        index
        for index, item in enumerate(placeholders)
        if item.kind in ("argument", "variable") and item.number is None
    ]
    unnumbered = set(by_order)
    kept = [index for index in used if index in unnumbered]
    if kept != by_order[: len(kept)] and not any(item.stars for item in placeholders):
        for number, index in enumerate(by_order, start=1):
            texts[index] = f"%{number}${texts[index][1:]}"

    def restore(m: re.Match[str]) -> str:
        index = int(m[1])
        return texts[index] if index < len(texts) else m.group()

    return _TOKEN.sub(restore, masked)
