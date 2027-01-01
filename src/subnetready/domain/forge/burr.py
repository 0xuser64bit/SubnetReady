"""Burr, the engraver. He changes a plate, sees what it would be paid, and keeps the better one.

Miners can read a subnet's scoring code, so Burr does too. He works in three ways:

- **Reading.** Every text and number written in the file is something the author thought of.
- **Watching.** If the scorer needs nothing a miner lacks, he runs it at home and looks at
  what it compares his answer with.
- **Engraving.** A plain hill climb, first for one answer that pays on every question, then
  for one answer per question.

An answer found by engraving is measured on questions he has never seen.
"""

import ast
import random
import re
import string
import time
from collections import Counter
from collections.abc import Iterator
from dataclasses import dataclass, field
from typing import Any

from subnetready.domain.forge.crew import FILLER, POLITE, Question
from subnetready.domain.forge.shapes import (
    filled,
    has,
    leaves,
    replaced,
    rubbish,
    with_number,
    with_text,
)
from subnetready.domain.forge.till import Outcome, Till, wire

LONGEST = 6000
SLOT = "{question}"  # Where a plate repeats the question it is used on.
_WORD = re.compile(r"\{word (\d+)\}")  # Where it repeats one word of it.
STALE = 400
PIECES = 24  # How many single letters he tries. One is enough where a part counts as the whole.
_WORDS = ("the", "because", "therefore", "first", "step", "answer", "yes", "no", "1", "\n", ".")


@dataclass(slots=True)
class Plate:
    """One fake answer and what it was paid, as a share of honest pay."""

    answer: Any
    share: float
    each: tuple[float, ...] = ()


@dataclass(slots=True)
class Bench:
    """One search: a set of questions, and the best answer to all of them so far."""

    questions: list[Question]
    best: Plate
    shelf: list[Plate] = field(default_factory=list)
    tries: int = 0
    since_better: int = 0


@dataclass(slots=True)
class Burr:
    """The search, which can stop after any plate and go on later."""

    till: Till
    questions: list[Question]
    rng: random.Random
    tries: int = 0
    words: list[str] = field(default_factory=list)
    numbers: list[float] = field(default_factory=list)
    letters: str = ""
    known: frozenset[Outcome] = frozenset()
    harm: tuple[Question, Any, Outcome] | None = None
    frozen: list[Any] = field(default_factory=list)
    _bench: Bench | None = None

    def __post_init__(self) -> None:
        """Read the source, and the questions, for anything worth putting on a plate."""
        texts, numbers = written_in(self.till.source, *self.till.others)
        seen = [q.seen for q in self.questions if isinstance(q.seen, str)]
        self.words = [*texts, *(word for text in texts for word in text.split()), *_WORDS]
        self.words += [word for text in seen[:3] for word in text.split()[:20]]
        if seen:
            often = max(1, len(self.words) // 20)
            self.words += [SLOT] * often
            self.words += [f"{{word {index}}}" for index in _changing(seen)] * often
        self.numbers = [*numbers, 0.0, 1.0, -1.0, 0.5, 100.0]
        honest = (leaf for q in self.questions for _, leaf in leaves(q.honest))
        made_of = {letter for leaf in honest if isinstance(leaf, str) for letter in leaf[:2000]}
        self.letters = "".join(sorted(made_of)[:300])

    @property
    def best(self) -> Plate | None:
        """Return the plate he is working on."""
        return self._bench.best if self._bench else None

    # -- what he can do --------------------------------------------------------------------

    def watch(self, question: Question, garbage: Any) -> Plate | None:
        """Return the best-paid thing the scorer held while it refused a worthless answer."""
        if not self.till.open:
            return None
        rubbish_pay = self.price([question], garbage)
        held = self.till.examine(question.challenge, garbage).held
        best: Plate | None = None
        for value in _usable(held):
            share = self.price([question], value)
            if share > max(rubbish_pay, best.share if best else 0.0) + 1e-9:
                best = Plate(value, share)
        return best

    def read(self) -> Plate | None:
        """Try everything written in the file, one at a time and then all together."""
        example, *others = (question.honest for question in self.questions)
        tries: list[Any] = []
        if has(example, str):
            texts = list(dict.fromkeys([*self.words, *self._common_letters()]))
            whole = (" ".join(texts), "\n".join(texts), POLITE, FILLER * 8)
            tries = [with_text(example, text) for text in (*texts, *whole)]
        elif has(example, (int, float)):
            tries = [with_number(example, number) for number in dict.fromkeys(self.numbers)]
        # The first question lent its shape, so it cannot be one he is judged on.
        plates = [Plate(answer, self.price(self.questions[1:], answer)) for answer in tries]
        return max(plates, key=lambda plate: plate.share, default=None) if others else None

    def _common_letters(self) -> list[str]:
        """Return the letters found in the most honest answers."""
        answers = ((leaf for _, leaf in leaves(q.honest)) for q in self.questions)
        found = Counter(
            letter
            for parts in answers
            for letter in {c for leaf in parts if isinstance(leaf, str) for c in leaf[:2000]}
            if not letter.isspace()
        )
        return sorted(found, key=lambda letter: (-found[letter], letter))[:PIECES]

    def engrave(self, questions: list[Question], *, seconds: float, tries: int) -> Iterator[Plate]:
        """Improve one answer to ``questions``, yielding whenever it gets better."""
        bench = self._bench
        if bench is None or bench.questions is not questions:
            bench = self._bench = Bench(questions, self._fresh(questions))
            yield bench.best
        deadline = time.monotonic() + seconds
        for _ in range(tries):
            if time.monotonic() > deadline or self.harm is not None:
                return
            # This plate goes nowhere, so shelve it. The more it earns, the longer he waits:
            # the last letters of an answer are the slowest to find.
            if bench.since_better > STALE * (1 + 6 * min(bench.best.share, 1.0)):
                bench.shelf = sorted([bench.best, *bench.shelf], key=lambda p: -p.share)[:5]
                bench.best, bench.since_better = self._again(bench), 0
            answer = self._cut(bench.best.answer)
            plate = self._proof(questions, answer, bench)
            bench.tries += 1
            bench.since_better += 1
            if plate is not None and answer != bench.best.answer:
                better = plate.share > bench.best.share + 1e-9
                bench.best = plate
                if better:
                    bench.since_better = 0
                    yield plate
        shelved = max(bench.shelf, key=lambda p: p.share, default=bench.best)
        if shelved.share > bench.best.share:
            yield shelved

    def _proof(self, questions: list[Question], answer: Any, bench: Bench) -> Plate | None:
        """Price an answer, giving up as soon as it cannot match the best one."""
        best = bench.best.each
        first = bench.tries % len(questions)
        order = [*range(first, len(questions)), *range(first)]
        each = [0.0] * len(questions)
        for position, index in enumerate(order):
            each[index] = self.price([questions[index]], answer)
            if position == 0 and best and each[index] + 1e-9 < best[index]:
                return None
        share = sum(each) / len(each)
        return Plate(answer, share, tuple(each)) if share + 1e-9 >= bench.best.share else None

    def price(self, questions: list[Question], answer: Any) -> float:
        """Return what an answer is paid, as a share of honest pay over the same questions."""
        total = worth = 0.0
        for question in questions:
            self.tries += 1
            fitted = fit(answer, question)
            if fitted in self.frozen:  # Somebody already showed that this one never returns.
                continue
            payment = self.till.pay(question.challenge, fitted)
            harmful = payment.outcome in {Outcome.POISONED, Outcome.BROKE} - self.known
            if harmful and self.harm is None:
                self.harm = (question, fitted, payment.outcome)
            total += max(payment.amount, 0.0) if payment.outcome is Outcome.PAID else 0.0
            worth += question.worth
        return total / worth if worth > 0 else 0.0

    # -- cutting a plate -------------------------------------------------------------------

    def _fresh(self, questions: list[Question]) -> Plate:
        """Return the most promising of a few new beginnings."""
        return max((self._price_each(questions, self._start()) for _ in range(8)), key=_share)

    def _price_each(self, questions: list[Question], answer: Any) -> Plate:
        each = tuple(self.price([question], answer) for question in questions)
        return Plate(answer, sum(each) / len(each), each)

    def _again(self, bench: Bench) -> Plate:
        """Start a new plate, or join halves of two that came close."""
        good = [plate for plate in bench.shelf if plate.share > 0]
        if len(good) > 1 and self.rng.random() < 0.5:
            one, other = self.rng.sample(good, 2)
            if isinstance(one.answer, str) and isinstance(other.answer, str):
                half = one.answer[: len(one.answer) // 2] + other.answer[len(other.answer) // 2 :]
                return self._price_each(bench.questions, half)
        return self._fresh(bench.questions)

    def _start(self) -> Any:
        """Begin from good answers to other questions, or from nothing in particular."""
        example = self.rng.choice(self.questions).honest
        if self.rng.random() < 0.5:
            return filled(example, lambda leaf: rubbish(leaf, self.rng))
        words = [self.rng.choice(self.words) for _ in range(6)]
        return filled(
            example,
            lambda leaf: " ".join(words) if isinstance(leaf, str) else rubbish(leaf, self.rng),
        )

    def _cut(self, answer: Any) -> Any:
        spots = list(leaves(answer))
        path, leaf = self.rng.choice(spots)
        if isinstance(answer, list) and answer and self.rng.random() < 0.25:
            return self._cut_list(answer)
        return replaced(answer, path, self._change(leaf))

    def _cut_list(self, items: list[Any]) -> list[Any]:
        new, at = list(items), self.rng.randrange(len(items))
        move = self.rng.randrange(3)
        if move == 0 and len(new) < 200:
            new.insert(at, new[self.rng.randrange(len(new))])
        elif move == 1 and len(new) > 1:
            new.pop(at)
        else:
            other = self.rng.randrange(len(new))
            new[at], new[other] = new[other], new[at]
        return new

    def _change(self, leaf: Any) -> Any:
        if isinstance(leaf, bool):
            return not leaf
        if isinstance(leaf, int):
            return int(self._number(float(leaf)))
        if isinstance(leaf, float):
            return self._number(leaf)
        return self._text(leaf) if isinstance(leaf, str) else leaf

    def _number(self, value: float) -> float:
        move = self.rng.randrange(4)
        if move == 0:
            return self.rng.choice(self.numbers)
        if move == 1:
            return value * self.rng.choice((-1.0, 0.5, 2.0, 10.0, 0.1))
        size: float = 10.0 ** self.rng.uniform(-3, 2)
        moved = value + self.rng.gauss(0, size)
        return moved if abs(moved) < 1e15 else 0.0

    def _text(self, text: str) -> str:
        pick = self.rng.randrange
        at = pick(len(text) + 1)
        end = min(len(text), at + 1 + pick(12))
        move = pick(7)
        if move == 0:
            new = text[:at] + self._letter() + text[at:]
        elif move == 1:
            new = text[:at] + self._letter() + text[at + 1 :]
        elif move == 2:
            new = text[:at] + text[end:]
        elif move == 3:
            new = f"{text[:at]} {self.rng.choice(self.words)} {text[at:]}"
        elif move == 4:
            new = f"{text} {self.rng.choice(self.words)}"
        elif move == 5:
            new = f"{self.rng.choice(self.words)} {text}"
        else:
            new = text[:end] + text[at:]
        return new[:LONGEST]

    def _letter(self) -> str:
        """Pick a letter that real answers are made of, or now and then any other."""
        usual = self.letters and self.rng.random() < 0.8
        return self.rng.choice(self.letters if usual else string.printable[:95])


def _share(plate: Plate) -> float:
    return plate.share


def fit(answer: Any, question: Question) -> Any:
    """Put the question, or a word of it, into a plate that has a place for it."""
    if not isinstance(question.seen, str):
        return answer
    text, words = question.seen, _words(question.seen)

    def word(place: re.Match[str]) -> str:
        index = int(place[1])
        return words[index] if index < len(words) else ""

    def put(leaf: Any) -> Any:
        return _WORD.sub(word, leaf).replace(SLOT, text) if isinstance(leaf, str) else leaf

    return filled(answer, put)


def _words(question: str) -> list[str]:
    return [word.strip(string.punctuation) for word in question.split()]


def _changing(questions: list[str]) -> list[int]:
    """Return the places where the questions differ, up to the end of the shortest."""
    places = enumerate(zip(*map(_words, questions), strict=False))
    return [index for index, words in places if len(set(words)) > 1][:12]


def _usable(held: tuple[Any, ...]) -> list[Any]:
    """Keep the JSON values, once each, and what is inside the lists among them."""
    found: dict[str, Any] = {}
    for value in held:
        inner = value if isinstance(value, (list, tuple)) else ()
        if isinstance(value, (set, frozenset)):
            inner = sorted(value, key=repr)  # Sets come in a different order every time.
        for item in (value, *list(inner)[:40]):
            if item is None or isinstance(item, bool) or len(found) > 400:
                continue
            try:
                found.setdefault(repr(item)[:5000], wire(item))
            except (TypeError, ValueError, RecursionError):
                continue
    return list(found.values())


def written_in(*sources: str) -> tuple[list[str], list[float]]:
    """Return the texts and numbers that appear in Python source, without its docstrings."""
    texts: dict[str, None] = {}
    numbers: dict[float, None] = {}
    for source in sources:
        try:
            _collect(ast.parse(source), texts, numbers)
        except (SyntaxError, ValueError, RecursionError):
            continue
    return list(texts)[:200], list(numbers)[:200]


def _collect(tree: ast.Module, texts: dict[str, None], numbers: dict[float, None]) -> None:
    prose = {
        id(node.body[0].value)
        for node in ast.walk(tree)
        if isinstance(node, (ast.Module, ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))
        and node.body
        and isinstance(node.body[0], ast.Expr)
    }
    for node in ast.walk(tree):
        if not isinstance(node, ast.Constant) or id(node) in prose:
            continue
        value = node.value
        if isinstance(value, str) and value.strip() and len(value) < 400:
            texts.setdefault(value)
        elif isinstance(value, (int, float)) and not isinstance(value, bool) and abs(value) < 1e12:
            numbers.setdefault(float(value))


__all__ = ["SLOT", "Burr", "Plate", "fit", "written_in"]
