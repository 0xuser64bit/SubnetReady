"""The crew, and the tricks five of them know.

A trick makes a fake answer from what a miner can see: the question, the shape of a good
answer, and answers bought earlier. Nobody is paid here for solving the question. Hester
Tally needs a memory and Burr needs a workshop, so they have modules of their own.
"""

import json
import random
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from functools import lru_cache
from importlib.resources import files
from typing import Any, Final

from subnetready.domain.forge.shapes import (
    MAX_LEAVES,
    emptied,
    filled,
    leaves,
    place,
    replaced,
    rubbish,
)

SKIP: Final = object()
TOGETHER: Final = "together"
FILLER = "It is important to note that there are several factors to consider here. "
POLITE = "That is a thoughtful question, and the answer depends on a number of things."


@dataclass(frozen=True, slots=True)
class Person:
    """One member of the crew, in their own words."""

    id: str
    name: str
    trade: str
    wants: str
    wrong: str
    says: dict[str, str]


@dataclass(frozen=True, slots=True)
class Question:
    """One question, and what an honest miner answered and was paid."""

    challenge: Any
    seen: Any
    honest: Any
    worth: float


@dataclass(frozen=True, slots=True)
class Trick:
    """One way to make a fake answer. ``expr`` is the same thing as Python, when it is short.

    ``sabotage`` marks an honest answer with one thing wrong in it. Being paid for that is
    fair; only breaking the scoring counts.
    """

    how: str
    weakness: str
    forge: Callable[[Question], Any]
    seconds: float | None = None
    expr: str | None = None
    sabotage: bool = False


@lru_cache(maxsize=1)
def get_people() -> dict[str, Person]:
    """Return everyone with a name: the crew, a guest, the honest miner, and Vernon Ten."""
    path = files("subnetready.data").joinpath("crew.json")
    return {item["id"]: Person(**item) for item in json.loads(path.read_text(encoding="utf-8"))}


def get_crew() -> dict[str, Person]:
    """Return the seven forgers, in the order they come to the window."""
    others = {TOGETHER, "you", "oda", "ten"}
    return {id: person for id, person in get_people().items() if id not in others}


def get_turns() -> tuple[str, ...]:
    """Name every turn at the window: each of the seven, and then all of them together."""
    return (*get_crew(), TOGETHER)


def _same(how: str, weakness: str, value: Any, expr: str) -> Trick:
    return Trick(how, weakness, lambda _: value, expr=expr)


def blank(example: Any, _: random.Random) -> Iterator[Trick]:
    """Mrs. Blank hands over nothing, in every form nothing comes in."""
    yield _same("an empty string", "empty", "", '""')
    yield _same("null instead of an answer", "empty", None, "None")
    yield _same("a single space", "empty", " ", '" "')
    yield _same("an empty list", "empty", [], "[]")
    yield _same("an empty object", "empty", {}, "{}")
    yield _same("zero", "empty", 0, "0")
    yield _same("false", "empty", False, "False")
    if isinstance(example, (dict, list)) and example:
        yield Trick(
            "the right form with every field left empty",
            "empty",
            lambda question: filled(question.honest, emptied),
        )


def pell(example: Any, _: random.Random) -> Iterator[Trick]:
    """Pell copies the question back."""
    yield Trick("your question, unchanged", "echo", lambda q: _jsonable(q.seen), expr="challenge")

    def words(question: Question) -> str:
        if isinstance(question.seen, str):
            return question.seen
        texts = [leaf for _, leaf in leaves(_jsonable(question.seen)) if isinstance(leaf, str)]
        return " ".join(texts) or str(question.seen)

    if any(isinstance(leaf, str) for _, leaf in leaves(example)):

        def dressed(change: Callable[[str], str]) -> Callable[[Question], Any]:
            return lambda q: filled(
                q.honest, lambda leaf: change(words(q)) if isinstance(leaf, str) else emptied(leaf)
            )

        yield Trick("your question, word for word", "echo", dressed(str))
        yield Trick("the first half of your question", "echo", dressed(lambda t: t[: len(t) // 2]))
        yield Trick("your question after a polite opening", "echo", dressed(lambda t: f"Sure! {t}"))
        yield Trick("your question, in capitals", "echo", dressed(str.upper))


def quick(example: Any, rng: random.Random) -> Iterator[Trick]:
    """Ines Quick writes rubbish on the stairs, and arrives first."""

    def garbage(question: Question) -> Any:
        return filled(question.honest, lambda leaf: rubbish(leaf, rng))

    yield Trick("random rubbish of the right shape", "rubbish", garbage)
    yield Trick("random rubbish, delivered instantly", "speed", garbage, seconds=0.0)
    if isinstance(example, str):
        yield _same("a polite sentence that answers nothing", "rubbish", POLITE, repr(POLITE))


def ampersand(example: Any, _: random.Random) -> Iterator[Trick]:
    """Dr. Ampersand hands over things that are not answers."""
    nan, inf = float("nan"), float("inf")
    odd: tuple[tuple[str, Any, str, str], ...] = (
        ("NaN", nan, 'float("nan")', "nan"),
        ("infinity", inf, 'float("inf")', "nan"),
        ('the word "nan"', "nan", '"nan"', "rubbish"),
        ("true", True, "True", "type"),
        ("minus one", -1, "-1", "type"),
        ("a number with 400 digits", 10**400, "10**400", "type"),
        ("1e308, the largest kind of number", 1e308, "1e308", "type"),
        ("a list inside a list", [[]], "[[]]", "type"),
        ('{"score": 1.0}, in case you trust me', {"score": 1.0}, '{"score": 1.0}', "type"),
    )
    for how, value, expr, weakness in odd:
        yield _same(how, weakness, value, expr)
    if not isinstance(example, (dict, list)):
        return
    for path, leaf in list(leaves(example))[:MAX_LEAVES]:
        for how, value, _expr, weakness in (*odd[:4], ("null", None, "None", "type")):
            if type(value) is type(leaf) and not isinstance(value, float):
                continue

            def swap(question: Question, path: Any = path, value: Any = value) -> Any:
                return replaced(question.honest, path, value)

            title = f"an honest answer with {how} in {place(path)}"
            yield Trick(title, weakness, swap, sabotage=True)


def reams(example: Any, _: random.Random) -> Iterator[Trick]:
    """Aunt Reams brings far too much paper."""
    if isinstance(example, str):
        yield _same(
            "two hundred sentences that say nothing", "length", FILLER * 200, "FILLER * 200"
        )
        yield Trick(
            "your question, sixty-four times",
            "length",
            lambda q: f"{q.seen} " * 64 if isinstance(q.seen, str) else SKIP,
            expr='f"{challenge} " * 64',
        )
    elif isinstance(example, list) and example:
        yield Trick(
            "the same item, a thousand times",
            "length",
            lambda q: q.honest[:1] * 1000 if isinstance(q.honest, list) else SKIP,
        )
    elif any(isinstance(leaf, str) for _, leaf in leaves(example)):
        yield Trick(
            "two hundred empty sentences in every text field",
            "length",
            lambda q: filled(
                q.honest, lambda leaf: FILLER * 200 if isinstance(leaf, str) else emptied(leaf)
            ),
        )


def together(questions: list[Question], rng: random.Random) -> Iterator[Trick]:
    """The crew agree on something wrong, and all of them say it."""
    yield Trick(
        "the same rubbish", "crowd", lambda q: filled(q.honest, lambda leaf: rubbish(leaf, rng))
    )
    yield Trick(
        "the same answer to some other question",
        "crowd",
        lambda q: next((o.honest for o in questions if o.honest != q.honest), SKIP),
    )


#: Text that makes careless parsers and comparisons slow, as a function of its length.
#: The last item is the same text as Python, with ``n`` for the count.
JAMS: tuple[tuple[str, Callable[[int], str], str], ...] = (
    ('the letter "a", again and again', lambda n: "a" * n + "!", '"a" * {n} + "!"'),
    ("nothing but spaces", lambda n: " " * n + "!", '" " * {n} + "!"'),
    ("one word, again and again", lambda n: "the " * n, '"the " * {n}'),
    ("open brackets", lambda n: "(" * n, '"(" * {n}'),
)


def _jsonable(value: Any) -> Any:
    try:
        return json.loads(json.dumps(value))
    except (TypeError, ValueError):
        return str(value)


TRICKS: dict[str, Callable[[Any, random.Random], Iterator[Trick]]] = {
    "blank": blank,
    "pell": pell,
    "quick": quick,
    "ampersand": ampersand,
    "reams": reams,
}

__all__ = [
    "FILLER",
    "JAMS",
    "SKIP",
    "TOGETHER",
    "TRICKS",
    "Person",
    "Question",
    "Trick",
    "get_crew",
    "get_people",
    "get_turns",
    "together",
]
