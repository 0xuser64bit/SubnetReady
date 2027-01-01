"""Hester Tally, who remembers every answer she has ever bought.

She beats scoring that never checks an answer against its own question, and tills that ask
the same things again.
"""

import random
import time
from collections.abc import Callable, Iterator
from typing import Any

from subnetready.domain.forge.crew import SKIP, Question, Trick
from subnetready.domain.forge.till import Till

BOOK_SIZE = 300
BOOK_SECONDS = 1.0
FRESH = 40


def old_answers(questions: list[Question]) -> Iterator[Trick]:
    """Sell good answers to questions nobody asked this time."""
    for offset, how in ((1, "a good answer to somebody else's question"), (3, "an older one")):
        if len(questions) <= offset:
            return
        shifted = {id(q): questions[(i + offset) % len(questions)] for i, q in enumerate(questions)}

        def sell(question: Question, book: dict[int, Question] = shifted) -> Any:
            other = book.get(id(question))
            return SKIP if other is None else other.honest

        yield Trick(how, "stale", sell)


def remembers(till: Till) -> tuple[float, int]:
    """Return how often a new question is one she has seen, and how many she had to see."""
    book: set[str] = set()
    started = time.monotonic()
    while len(book) < BOOK_SIZE:
        before = len(book)
        book.add(_key(till))
        if len(book) == before and len(book) * 4 < BOOK_SIZE and _closed(till, book):
            break
        if time.monotonic() - started > BOOK_SECONDS:
            break
    hits = sum(_key(till) in book for _ in range(FRESH))
    return hits / FRESH, len(book)


def _closed(till: Till, book: set[str]) -> bool:
    """Whether the next few questions are all old, so reading on is pointless."""
    return all(_key(till) in book for _ in range(FRESH))


def same_sequence(reopen: Callable[[], Till]) -> bool:
    """Whether restarting the validator asks the same questions in the same order."""
    runs = []
    dice = random.getstate()
    try:
        for _ in range(2):
            random.seed()  # Anything that is the same twice was made the same by the till.
            till = reopen()
            runs.append([_key(till) for _ in range(6)])
    finally:
        random.setstate(dice)  # They belong to whoever called, not to her.
    return runs[0] == runs[1]


def _key(till: Till) -> str:
    return repr(till.seen_by_miner(till.new_challenge()))


__all__ = ["old_answers", "remembers", "same_sequence"]
