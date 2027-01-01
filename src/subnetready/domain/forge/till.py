"""The till: the functions that decide whether an answer gets paid.

A till is a Python file with the shape ``subnetready init`` generates: something that asks a
question, something that answers it honestly, and something that scores an answer. This module
finds those functions, works out how to call them, and records what each payment did.
"""

import inspect
import json
import math
import sys
from collections.abc import Callable, Iterator, Mapping
from dataclasses import dataclass, field
from enum import Enum
from typing import Any

from subnetready.domain.forge.exhibit import Exhibit, watch
from subnetready.domain.text import split_lines

_NAMES: dict[str, tuple[str, ...]] = {
    "score": ("score", "reward", "grade", "get_rewards"),
    "new_challenge": ("new_challenge", "make_challenge", "generate_challenge"),
    "solve": ("solve",),
    "public": ("public",),
    "reference": ("reference",),
}
_ROLES: dict[str, frozenset[str]] = {
    "challenge": frozenset(
        {"challenge", "prompt", "query", "question", "task", "problem", "input", "inputs"}
    ),
    "answer": frozenset(
        {"answer", "response", "output", "prediction", "completion", "result", "solution"}
    ),
    "answers": frozenset({"answers", "responses", "outputs", "predictions", "completions"}),
    "reference": frozenset({"expected", "reference", "truth", "ground_truth", "label", "target"}),
    "seconds": frozenset(
        {"seconds", "elapsed", "duration", "latency", "response_time", "process_time", "took"}
    ),
    "timeout": frozenset({"timeout", "time_limit", "max_time"}),
}


#: How many honest miners stand beside a forger when the scoring compares miners.
ROOM = 4


class TillError(ValueError):
    """The file cannot be used as a till. The message says what is missing."""


class MissingPart(TillError):
    """The file scores answers, but cannot ask or answer a question."""


class Outcome(str, Enum):
    """What one answer did to the scoring function."""

    REFUSED = "refused"
    PAID = "paid"
    POISONED = "poisoned"
    BROKE = "broke"


@dataclass(frozen=True, slots=True)
class Payment:
    """The result of scoring one answer."""

    outcome: Outcome
    amount: float = 0.0
    error: str = ""


@dataclass(frozen=True, slots=True)
class Till:
    """A scoring function with everything needed to call it."""

    name: str
    source: str
    score: Callable[..., Any]
    score_name: str
    roles: tuple[tuple[str, str], ...]
    new_challenge: Callable[[], Any]
    solve: Callable[[Any], Any]
    public: Callable[[Any], Any] | None = None
    reference: Callable[[Any], Any] | None = None
    timeout: float = 12.0
    errors_score_zero: bool = False
    asks: int | None = None
    names: Mapping[str, str] = field(default_factory=dict)
    waits: frozenset[str] = frozenset()
    others: tuple[str, ...] = ()  # The source of other files of the project that it runs.
    company: dict[int, tuple[Any, str]] = field(default_factory=dict, compare=False)

    @property
    def asks_text(self) -> str:
        """Return the line where questions are made."""
        return split_lines(self.source)[self.asks - 1].strip() if self.asks else ""

    @property
    def times_answers(self) -> bool:
        """Whether the scoring function looks at how long an answer took."""
        return any(role == "seconds" for _, role in self.roles)

    @property
    def open(self) -> bool:
        """Whether a miner could run this scoring function at home.

        True when everything it needs is in the question a miner receives.
        """
        known = self.public is None and all(role != "reference" for _, role in self.roles)
        return known and not self.compares

    @property
    def compares(self) -> bool:
        """Whether the scoring function sees everybody's answers at once."""
        return any(role == "answers" for _, role in self.roles)

    def seen_by_miner(self, challenge: Any) -> Any:
        """Return the part of a challenge that is sent to miners."""
        return finish(self.public(challenge)) if self.public else challenge

    def honest_seconds(self) -> float:
        """Return how long the honest miner is assumed to take: a quarter of the limit."""
        return self.timeout / 4

    def honest_room(self, challenge: Any) -> list[Any]:
        """Return what the honest miners in the room answer. They are asked once."""
        if id(challenge) not in self.company:
            answers = json.dumps([self.solve(challenge) for _ in range(ROOM)])
            # The question is kept too, so that no later one can be taken for it.
            self.company[id(challenge)] = challenge, answers
        honest: list[Any] = json.loads(self.company[id(challenge)][1])
        return honest

    def call(self, challenge: Any, answer: Any, seconds: float, copies: int = 1) -> Any:
        """Score one answer and return whatever the function returned for it."""
        raw = self.call_all(challenge, answer, seconds, copies)
        if self.compares:  # Who ruins a neighbour's score ruins the whole round.
            raw = next(filter(_not_a_number, raw), raw[-1])
        return raw[0] if isinstance(raw, tuple) and raw else raw

    def call_all(self, challenge: Any, answer: Any, seconds: float, copies: int) -> Any:
        """Call the scoring function and return what it returned.

        A function that compares miners gets a full room: alone, the worst answer is also the
        best one, and nothing could be said about it. The honest miners come first.
        """
        given = [*self.honest_room(challenge), *[answer] * copies] if self.compares else answer
        positional: list[Any] = []
        named: dict[str, Any] = {}
        for name, role in self.roles:
            value = self._value(role, challenge, given, seconds)
            if name.startswith("*"):
                named[name[1:]] = value
            else:
                positional.append(value)
        raw = finish(self.score(*positional, **named))
        if self.compares:
            if isinstance(raw, tuple) and len(raw) != len(given):
                raw = raw[0]  # The scores, and something for the log.
            raw = list(raw) if isinstance(raw, Iterator) else raw
            if isinstance(raw, Mapping):
                msg = "it returned a dict, and the forgers need one score for each answer, in order"
                raise TypeError(msg)
            if len(raw) != len(given):
                msg = f"{len(given)} answers got {len(raw)} scores"
                raise ValueError(msg)
            raw = [one[0] if isinstance(one, tuple) and one else one for one in raw]
        return raw

    def _value(self, role: str, challenge: Any, answer: Any, seconds: float) -> Any:
        if role == "challenge":
            return challenge
        if role in {"answer", "answers"}:
            return answer
        if role == "seconds":
            return seconds
        if role == "timeout":
            return self.timeout
        return finish((self.reference or self.solve)(challenge))

    def call_text(self, challenge: str, answer: str, seconds: str) -> str:
        """Return the Python that calls the scoring function, for a generated test."""
        known = {
            "challenge": challenge,
            "answer": answer,
            "answers": f"[*others, *[{answer}] * copies]",
            "seconds": seconds,
            "timeout": f"{self.timeout:g}",
            "reference": f"{'reference' if self.reference else 'solve'}({challenge})",
        }
        parts = [
            f"{name[1:]}={known[role]}" if name.startswith("*") else known[role]
            for name, role in self.roles
        ]
        text = f"till.{self.score_name}({', '.join(parts)})"
        return f"asyncio.run({text})" if "score" in self.waits else text

    def pay(
        self, challenge: Any, answer: Any, seconds: float | None = None, copies: int = 1
    ) -> Payment:
        """Score one answer the way a validator would, and never raise."""
        took = self.honest_seconds() if seconds is None else seconds
        try:
            raw = self.call(challenge, wire(answer), took, copies)
            if raw is None:
                return self._broke("the scoring function returned None instead of a number")
            amount = float(raw)
        except KeyboardInterrupt:
            raise
        except BaseException as error:  # Anything a stranger's answer can raise, SystemExit too.
            return self._broke(f"{type(error).__name__}: {error}"[:300])
        if not math.isfinite(amount):
            return Payment(Outcome.POISONED, amount)
        return Payment(Outcome.PAID if amount > 0 else Outcome.REFUSED, amount)

    def _broke(self, error: str) -> Payment:
        if self.errors_score_zero:
            return Payment(Outcome.REFUSED, 0.0, error)
        return Payment(Outcome.BROKE, 0.0, error)

    def examine(
        self, challenge: Any, answer: Any, seconds: float | None = None, copies: int = 1
    ) -> Exhibit:
        """Score one answer again, watching which line decided and what it compared."""
        took = self.honest_seconds() if seconds is None else seconds

        def score(disguised: Any) -> Any:
            return self.call(challenge, disguised, took, copies)

        return watch(self.score, score, challenge, wire(answer), self.name, self.source)


def _not_a_number(score: Any) -> bool:
    try:
        return not math.isfinite(float(score))
    except (TypeError, ValueError, OverflowError):  # Another complaint, for pay() to make.
        return False


def finish(value: Any) -> Any:
    """Return the result of a call that may have been to an ``async def`` function."""
    if not inspect.iscoroutine(value):
        return value
    if sys.platform == "emscripten":  # A browser has no loop to block on.
        try:
            value.send(None)
        except StopIteration as done:
            return done.value
        value.close()
        msg = "this function waits for something outside the file, which a browser cannot do"
        raise TillError(msg)
    import asyncio

    return asyncio.run(value)


def wire(value: Any) -> Any:
    """Return what a validator receives after an answer crosses the network as JSON."""
    return json.loads(json.dumps(value))


def open_till(
    namespace: Mapping[str, Any],
    source: str,
    name: str,
    *,
    score: str | None = None,
    timeout: float = 12.0,
    errors_score_zero: bool = False,
) -> Till:
    """Find the till's functions in a module and work out how to call them."""
    found: dict[str, Callable[..., Any] | None] = {}
    for part, names in _NAMES.items():
        wanted = (score,) if part == "score" and score else names
        found[part] = next((namespace[n] for n in wanted if callable(namespace.get(n))), None)
    function = found["score"]
    if function is None:
        asked = score or "score, reward, grade or get_rewards"
        msg = f"{name} has no function named {asked}. That is the one the forgers try to fool."
        raise TillError(msg)
    for part, purpose in (
        ("new_challenge", "returns a question to send to a miner"),
        ("solve", "takes a question and returns an honest answer"),
    ):
        if found[part] is None:
            msg = f"{name} has no {part}(). Add one that {purpose}."
            raise MissingPart(msg)
    new_challenge, solve = found["new_challenge"], found["solve"]
    assert new_challenge is not None and solve is not None
    return Till(
        name=name,
        source=source,
        score=function,
        score_name=score or _name(function, "score"),
        roles=_bind(function, name),
        new_challenge=lambda: finish(new_challenge()),
        solve=lambda challenge: finish(solve(challenge)),
        public=found["public"],
        reference=found["reference"],
        timeout=timeout,
        errors_score_zero=errors_score_zero,
        asks=_line_of(new_challenge, function, source),
        names={part: _name(f, part) for part, f in found.items() if f is not None},
        waits=frozenset(
            part
            for part, f in found.items()
            if f is not None and inspect.iscoroutinefunction(inspect.unwrap(f))
        ),
    )


def _name(function: Callable[..., Any], default: str) -> str:
    return str(getattr(function, "__name__", default))


def _line_of(function: Callable[..., Any], scorer: Callable[..., Any], source: str) -> int | None:
    """Return where a function starts, if it is in the same file as the scorer."""
    code = getattr(inspect.unwrap(function), "__code__", None)
    home = getattr(inspect.unwrap(scorer), "__code__", None)
    if code is None or home is None or code.co_filename != home.co_filename:
        return None
    line: int = code.co_firstlineno
    return line if 0 < line <= len(split_lines(source)) else None


def role_of(parameter: str) -> str:
    """Return what a parameter of a scoring function stands for, or an empty string."""
    return next((role for role, names in _ROLES.items() if parameter.lower() in names), "")


def _bind(function: Callable[..., Any], name: str) -> tuple[tuple[str, str], ...]:
    """Match each parameter to what it means. A leading ``*`` marks one passed by keyword."""
    roles: list[tuple[str, str]] = []
    unknown: list[int] = []
    by_keyword = False
    for parameter in inspect.signature(function).parameters.values():
        if parameter.kind in (parameter.VAR_POSITIONAL, parameter.VAR_KEYWORD):
            continue
        role = role_of(parameter.name)
        by_keyword = by_keyword or parameter.kind is parameter.KEYWORD_ONLY
        if not role and parameter.default is not parameter.empty:
            by_keyword = True  # It keeps its default, so what follows cannot go by position.
            continue
        if not role:
            unknown.append(len(roles))
        roles.append((f"{'*' if by_keyword else ''}{parameter.name}", role))
    taken = {role for _, role in roles}
    missing = [] if taken & {"answer", "answers"} else ["answer"]
    if "challenge" not in taken and len(unknown) > len(missing):
        missing.insert(0, "challenge")
    for index, role in zip(unknown, missing, strict=False):
        roles[index] = (roles[index][0], role)
    left = [parameter.lstrip("*") for parameter, role in roles if not role]
    if left or not any(role in {"answer", "answers"} for _, role in roles):
        wanted = f"a value for {', '.join(left)}" if left else "no answer at all"
        msg = (
            f"{getattr(function, '__name__', 'score')}() in {name} asks for {wanted}. Wrap it in "
            "a function that takes (challenge, answer), and optionally seconds and timeout."
        )
        raise TillError(msg)
    return tuple(roles)


__all__ = [
    "ROOM",
    "Exhibit",
    "MissingPart",
    "Outcome",
    "Payment",
    "Till",
    "TillError",
    "finish",
    "open_till",
    "wire",
]
