"""What the model is asked, and how its answer is read."""

from __future__ import annotations

import json
import re
from collections.abc import Iterator
from dataclasses import dataclass, field
from typing import Any

from polyglot.lint.placeholders import Placeholder

MAX_BATCH_STRINGS = 40
MAX_BATCH_CHARS = 6000

_SYSTEM = """\
You translate the strings of an app's user interface from {source} to {target}.
The user sends a JSON array. Each item has an "id", the "text" to translate,
and context that must not be translated: its "key" in the code, a "comment"
by the developer, "previous" (the string before it), "max_length" (in
characters), "form" (the plural form that is needed, and the numbers that it
is for), and "terms" (words of the text, and what each one must be in the
translation).
Answer with one JSON object that maps every id to its translation, and
nothing else. Keep tokens such as ⟦0⟧ exactly as they are, and place them
where {target} grammar needs them. Keep Markdown, HTML tags, line breaks, and
spaces at the start and end.\
"""


@dataclass
class Item:
    """One string to translate."""

    key: str
    label: str
    source: str
    masked: str
    placeholders: list[Placeholder] = field(default_factory=list)
    # What the prompt says about it, such as {"comment": "..."}.
    context: dict[str, Any] = field(default_factory=dict)

    def size(self) -> int:
        """Its characters in the prompt."""
        return len(json.dumps([self.masked, self.context], ensure_ascii=False))


class BadAnswer(ValueError):
    """The model's answer isn't the JSON object it was asked for."""


def batches(
    items: list[Item],
    max_count: int = MAX_BATCH_STRINGS,
    max_chars: int = MAX_BATCH_CHARS,
) -> Iterator[list[Item]]:
    """Split items into batches within both limits, in order.

    An item that is longer than the limit gets a batch of its own.
    """
    batch: list[Item] = []
    chars = 0
    for item in items:
        size = item.size()
        if batch and (len(batch) >= max_count or chars + size > max_chars):
            yield batch
            batch, chars = [], 0
        batch.append(item)
        chars += size
    if batch:
        yield batch


def build(source: str, target: str, items: list[Item]) -> tuple[str, str]:
    """The system prompt and the message for a batch."""
    rows = [
        {"id": str(number), "text": item.masked, **item.context}
        for number, item in enumerate(items, start=1)
    ]
    message = json.dumps(rows, ensure_ascii=False, indent=1)
    return _SYSTEM.format(source=source, target=target), message


def read(answer: str, count: int) -> list[str]:
    """The translations in an answer, in the order of the batch."""
    obj = _find_object(answer)
    values = [obj.get(str(number)) for number in range(1, count + 1)]
    if missing := [str(i) for i, v in enumerate(values, 1) if not isinstance(v, str)]:
        raise BadAnswer(f"no translation for id {', '.join(missing[:5])}")
    return [value for value in values if isinstance(value, str)]


def _find_object(answer: str) -> dict[str, Any]:
    """The JSON object in an answer, also in a code fence or after thoughts."""
    text = re.sub(r"\A\s*<think>.*?</think>", "", answer, flags=re.DOTALL)
    start, end = text.find("{"), text.rfind("}")
    try:
        obj = json.loads(text[start : end + 1], strict=False)
    except (ValueError, RecursionError) as exc:
        raise BadAnswer("the answer is not a JSON object") from exc
    if not isinstance(obj, dict):
        raise BadAnswer("the answer is not a JSON object")
    return obj
