"""Building fake answers in the shape of real ones.

Answers cross the network as JSON, so everything here is a JSON value.
"""

import math
import random
import string
from collections.abc import Callable, Iterator
from typing import Any

Path = tuple[Any, ...]
MAX_LEAVES = 12


def leaves(value: Any, path: Path = ()) -> Iterator[tuple[Path, Any]]:
    """Yield every scalar inside an answer, with the keys that lead to it."""
    if isinstance(value, dict) and value:
        for key, item in value.items():
            yield from leaves(item, (*path, key))
    elif isinstance(value, list) and value:
        for index, item in enumerate(value):
            yield from leaves(item, (*path, index))
    else:
        yield path, value


def replaced(value: Any, path: Path, new: Any) -> Any:
    """Return a copy of an answer with one scalar changed."""
    if not path:
        return new
    head, *rest = path
    if isinstance(value, dict):
        return {k: replaced(v, tuple(rest), new) if k == head else v for k, v in value.items()}
    return [replaced(v, tuple(rest), new) if i == head else v for i, v in enumerate(value)]


def filled(value: Any, change: Callable[[Any], Any]) -> Any:
    """Return a copy of an answer with every scalar changed."""
    if isinstance(value, dict):
        return {key: filled(item, change) for key, item in value.items()}
    if isinstance(value, list):
        return [filled(item, change) for item in value]
    return change(value)


def with_text(example: Any, text: str) -> Any:
    """Return an answer of the same shape with one text in every text field."""
    return filled(example, lambda leaf: text if isinstance(leaf, str) else leaf)


def with_number(example: Any, number: float) -> Any:
    """Return an answer of the same shape with one number in every numeric field."""

    def change(leaf: Any) -> Any:
        if isinstance(leaf, bool) or not isinstance(leaf, (int, float)):
            return leaf
        return type(leaf)(number)

    return filled(example, change)


def has(value: Any, kind: type | tuple[type, ...]) -> bool:
    """Whether an answer holds a value of this type. Booleans are not numbers here."""
    return any(
        isinstance(leaf, kind) and (kind is bool or not isinstance(leaf, bool))
        for _, leaf in leaves(value)
    )


def emptied(value: Any) -> Any:
    """Return the emptiest value of the same type."""
    if isinstance(value, bool):
        return False
    return type(value)() if isinstance(value, (str, int, float)) else value


def rubbish(value: Any, rng: random.Random) -> Any:
    """Return a value of the same type and size that means nothing."""
    if isinstance(value, bool):
        return rng.random() < 0.5
    if isinstance(value, int):
        return rng.randrange(1, 10 ** max(1, min(len(str(abs(value))), 15)))
    if isinstance(value, float):
        size = abs(value) if math.isfinite(value) and abs(value) > 1 else 1.0
        return round(rng.random() * size, 4)
    if isinstance(value, str):
        letters = string.ascii_lowercase
        return "".join(
            character if character.isspace() else rng.choice(letters)
            for character in (value or "nothing")[:4000]
        )
    return value


def place(path: Path) -> str:
    """Name a position inside an answer."""
    return "".join(f"[{key!r}]" for key in path)


def show(value: Any, limit: int = 160) -> str:
    """Write a value for a person to read, shortened in the middle."""
    text = value if isinstance(value, str) else to_python(value, limit * 4)
    if len(text) <= limit:
        return text
    head = limit * 2 // 3
    return f"{text[:head]} … {text[-(limit - head - 20) :]} ({len(text):,} characters)"


def to_python(value: Any, limit: int | None = None) -> str:
    """Write a JSON value as Python that evaluates to it, ``NaN`` and infinity included."""
    if isinstance(value, float) and not math.isfinite(value):
        return f'float("{value}")'
    if isinstance(value, list):
        return f"[{', '.join(to_python(item) for item in _first(value, limit))}]"
    if isinstance(value, dict):
        items = (f"{key!r}: {to_python(item)}" for key, item in value.items())
        return f"{{{', '.join(items)}}}"
    return repr(value)


def _first(items: list[Any], limit: int | None) -> list[Any]:
    return items if limit is None else items[:limit]


__all__ = [
    "MAX_LEAVES",
    "emptied",
    "filled",
    "has",
    "leaves",
    "place",
    "replaced",
    "rubbish",
    "show",
    "to_python",
    "with_number",
    "with_text",
]
