"""Oda's repairs: checks that refuse what the crew got through, and nothing else.

A repair is one plain function above the scoring, which the scoring itself never notices. A
check stays in it only if it stops something that worked, and only if every honest answer
still earns what it did. What no check can decide, such as whether an answer is true, is left
to whoever owns the subnet, because a repair that pretends to is worse than a hole.
"""

import ast
import json
import math
import re
from collections import Counter
from collections.abc import Callable, Iterable, Iterator
from copy import deepcopy
from dataclasses import dataclass, field, replace
from typing import Any

from subnetready.domain.forge.crew import Question, get_people
from subnetready.domain.forge.shop import TOLERATE, Crime, Ending, Shop, Tell, Visit, ask
from subnetready.domain.forge.till import Outcome, Till

NAME = "only_work"
ROUNDS = 5
HONEST = 16
_INDENT = " " * 8
_HUGE = "1e300"
_AND = "\0and "  # A zero byte is where a long line may be broken. No key holds one.
_VERBS = {
    Ending.PAID: "was paid for",
    Ending.BROKE: "broke the scoring with",
    Ending.POISONED: "got a score that is not a number for",
    Ending.JAMMED: "held up the scoring with",
}
#: Weaknesses that earn a little everywhere, so that a bar can be put above them.
_LOW = frozenset({"rubbish", "speed", "length", "empty", "type", "echo"})
#: What no check on one answer can settle. Burr's plates are among these: a check may well stop
#: the plate he brought, but he has the next one ready, and the hole would only look closed.
_HUMAN = frozenset({"sequence", "repeat", "stale", "lost", "keywords", "climb", "oracle"})


class CannotMend(ValueError):
    """There is nothing a check could do here. The message says why."""


@dataclass(frozen=True, slots=True)
class Mended:
    """A till's new source, and who each check in it stops."""

    text: str
    checks: tuple[str, ...]
    unseeded: bool = False  # Whether a constant seed was taken out.
    stuck: dict[str, float] = field(default_factory=dict)  # What would still freeze it.


@dataclass(frozen=True, slots=True)
class _Check:
    """One condition that an answer has to meet, or its pay."""

    kind: str
    conditions: tuple[str, ...]
    of_pay: bool = False
    note: str = ""


@dataclass(frozen=True, slots=True)
class _Case:
    """An answer and what the scoring paid for it, so that checks are tried without scoring."""

    question: Question
    answer: Any
    amount: float
    seconds: float | None = None
    crime: Crime | None = None


def mend(
    visit: Visit, load: Callable[[str], Callable[[], Till]], options: dict[str, Any]
) -> Mended:
    """Close what checks can close. ``load`` opens a till from its text.

    The crew reports only the best of what it tried, so it is sent back to the mended till
    until it finds nothing new that a check could stop.
    """
    if not visit.crimes:
        msg = "Nothing here has to be mended."
        raise CannotMend(msg)
    bench = _Bench(visit, options.get("tell", lambda _: None))
    best: Mended | None = None
    for _ in range(ROUNDS):
        found = bench.repair()
        if found is None:
            break
        found = replace(found, stuck=bench.still_stuck(options))
        if found == best:
            break
        best = found
        bench.learn(Shop(load(found.text), **{**options, "stuck": found.stuck}).run())
    if best is None:
        msg = (
            "No check can close this, because every one of these answers looks like an honest "
            "one from the outside. What to change is in the confessions."
        )
        raise CannotMend(msg)
    return best


@dataclass(slots=True)
class _Bench:
    """Tries checks on what the crew handed over and on honest answers."""

    visit: Visit
    tell: Tell
    till: Till = field(init=False)
    scorer: ast.FunctionDef | ast.AsyncFunctionDef = field(init=False)
    honest: list[_Case] = field(init=False)
    crimes: list[_Case] = field(init=False, default_factory=list)
    reseed: bool = field(init=False, default=False)
    stopped: set[str] = field(init=False, default_factory=set)

    def __post_init__(self) -> None:
        """Find the scoring function, and have more questions answered honestly."""
        self.till = self.visit.till
        self.scorer = self._find()
        self.honest = [_Case(q, q.honest, q.worth) for q in ask(self.till, HONEST, self.tell)]
        self.learn(self.visit)

    def _find(self) -> ast.FunctionDef | ast.AsyncFunctionDef:
        till = self.till
        if till.compares:
            msg = (
                f"{till.score_name}() compares miners with each other, and no check on a single "
                "answer can tell who is right. What to change is in the confessions."
            )
            raise CannotMend(msg)
        tree = ast.parse(till.source)
        names = {getattr(node, "name", "") for node in tree.body}
        if NAME in names:
            msg = f"{till.name} already has {NAME}(). What is left needs you."
            raise CannotMend(msg)
        for node in tree.body:
            if (
                isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
                and node.name == till.score_name
                and not (node.args.vararg or node.args.kwarg)
            ):
                return node
        msg = (
            f"{till.score_name}() is not written in {till.name}, so it has to be mended elsewhere."
        )
        raise CannotMend(msg)

    def learn(self, visit: Visit) -> None:
        """Take note of what worked, and of what it was paid."""
        for crime in visit.crimes:
            if crime.weakness == "sequence":
                self.reseed = True
            if crime.weakness in _HUMAN:
                continue
            amount = math.nan
            if crime.ending is not Ending.JAMMED:  # That one may never come back.
                payment = self.till.pay(crime.question.challenge, crime.answer, crime.seconds)
                amount = payment.amount if payment.outcome is not Outcome.BROKE else math.nan
            case = _Case(crime.question, crime.answer, amount, crime.seconds, crime)
            self.crimes.append(case)

    def still_stuck(self, options: dict[str, Any]) -> dict[str, float]:
        """Return the notes that froze the scoring and would still reach it."""
        stuck: dict[str, float] = options.get("stuck", {})
        return {how: took for how, took in stuck.items() if how not in self.stopped}

    def repair(self) -> Mended | None:
        """Choose the fewest checks that stop the most, and write them into the source."""
        kept = [check for check in self._checks() if self._spares_honest([check])]
        kept += [bar for bar in [self._bar(kept)] if bar and self._spares_honest([*kept, bar])]
        through = self._through(kept)
        for check in reversed(kept.copy()):
            fewer = [other for other in kept if other is not check]
            needed = check.kind == "type" and any(not other.of_pay for other in fewer)
            if not needed and self._through(fewer) == through:
                kept = fewer
        self.stopped = {
            case.crime.how
            for index, case in enumerate(self.crimes)
            if case.crime and index not in through
        }
        seed = self._seed() if self.reseed else None
        if not kept and seed is None:
            return None
        notes = [self._note(check, kept) for check in kept]
        text = _insert(
            self.till.source, self.scorer, self._write(kept, notes) if kept else [], seed
        )
        if seed is not None:
            notes.append("Hester Tally knew the questions, because the seed was a constant.")
        return Mended(text, tuple(notes), unseeded=seed is not None)

    # -- trying checks ------------------------------------------------------------------------

    def _pays(self, checks: list[_Check], case: _Case) -> float:
        """Return what an answer earns once these checks stand in front of the scoring."""
        names = self.till.names
        room: dict[str, Any] = {names.get("public", "public"): self.till.public}
        lines = self._write(checks, [""] * len(checks), _bare(self.scorer.args))
        exec("import functools\n" + "\n".join(lines), room)

        def paid(*_: Any, **__: Any) -> float:
            return case.amount

        async def paid_later(*_: Any, **__: Any) -> float:
            return case.amount

        waits = isinstance(self.scorer, ast.AsyncFunctionDef)
        guarded = replace(self.till, score=room[NAME](paid_later if waits else paid))
        seconds = self.till.honest_seconds() if case.seconds is None else case.seconds
        return float(guarded.call(case.question.challenge, case.answer, seconds))

    def _spares_honest(self, checks: list[_Check]) -> bool:
        """Whether every honest answer still earns exactly what it did."""
        try:
            return all(self._pays(checks, case) == case.amount for case in self.honest)
        except Exception:  # A check that cannot even read an honest answer is no check.
            return False

    def _through(self, checks: list[_Check]) -> set[int]:
        """Return which crimes would still work, by number."""
        limit = TOLERATE * self.visit.worth
        left = set()
        for index, case in enumerate(self.crimes):
            try:
                stopped = self._pays(checks, case) <= limit
            except Exception:
                stopped = False
            if not stopped:  # What is not a number is not small either.
                left.add(index)
        return left

    def _note(self, check: _Check, kept: list[_Check]) -> str:
        """Say whom a check is there for."""
        without = self._through([other for other in kept if other is not check])
        stops = without - self._through(kept)
        if not stops:
            stops = set(range(len(self.crimes))) - self._through([check])
        crime = next((self.crimes[i].crime for i in sorted(stops)), None)
        who = ""
        if crime is not None:
            how = crime.how.replace("\n", " ")
            who = f"{get_people()[crime.forger].name} {_VERBS[crime.ending]} {how}."
        return " ".join(filter(None, [who, check.note])) or "Every honest answer passes this."

    # -- what to check ------------------------------------------------------------------------

    def _checks(self) -> Iterator[_Check]:
        examples = [case.answer for case in self.honest]
        answer = next(name.lstrip("*") for name, role in self.till.roles if role == "answer")
        for kind in ("type", "blank", "length"):
            conditions = tuple(_conditions(kind, answer, examples))
            if conditions:
                yield _Check(kind, conditions)
        asked = self._asked()
        if asked and all(isinstance(example, str) for example in examples):
            given = f"{answer}.strip().casefold()"
            yield _Check("echo", (f"{given} not in {asked}",))
            yield _Check("echo", (f"{asked} not in {given}",))
        if all(isinstance(self._raw(case), (int, float)) for case in self.honest[:1]):
            yield _Check("finite", (f"-{_HUGE} < pay < {_HUGE}",), of_pay=True)

    def _raw(self, case: _Case) -> Any:
        took = self.till.honest_seconds()
        return self.till.call_all(case.question.challenge, case.answer, took, 1)

    def _asked(self) -> str:
        """Write the question as a miner reads it, if it is text."""
        name = next((n.lstrip("*") for n, role in self.till.roles if role == "challenge"), "")
        if not name or not all(isinstance(case.question.seen, str) for case in self.honest):
            return ""
        seen = name if self.till.public is None else f"{self.till.names['public']}({name})"
        return f"{seen}.casefold()"

    def _bar(self, checks: list[_Check]) -> _Check | None:
        """Put a bar between what rubbish earns and what honest work does."""
        left = [self.crimes[index] for index in self._through(checks)]
        low = [
            case.amount
            for case in left
            if case.crime and case.crime.weakness in _LOW and math.isfinite(case.amount)
        ]
        paid = [case.amount for case in self.honest if case.amount > 0]
        if not low or not paid or max(low) > 0.75 * min(paid):
            return None
        if not any(check.kind == "finite" for check in self._checks()):
            return None  # The scoring returns more than a number.
        bar = float(f"{(max(low) + min(paid)) / 2:.2g}")
        note = (
            f"That earned up to {max(low):.2g}. Honest work earned {min(paid):.2g} or more on "
            f"{len(paid)} questions. Check this bar against your own miners."
        )
        return _Check("bar", (f"pay > {bar:g}",), of_pay=True, note=note)

    # -- writing ------------------------------------------------------------------------------

    def _write(
        self, checks: list[_Check], notes: list[str], given: ast.arguments | None = None
    ) -> list[str]:
        """Write the function that stands in front of the scoring."""
        given, name = given or self.scorer.args, self.till.score_name
        waits = isinstance(self.scorer, ast.AsyncFunctionDef)
        plain = [arg.arg for arg in (*given.posonlyargs, *given.args)]
        call = ", ".join([*plain, *(f"{arg.arg}={arg.arg}" for arg in given.kwonlyargs)])
        call = f"{'await ' if waits else ''}score({call})"
        lines = [
            f"def {NAME}(score):",
            f'    """Refuse what SubnetReady\'s forgers got through {name}()."""',
            "",
            "    @functools.wraps(score)",
            f"    {'async ' if waits else ''}def checked({ast.unparse(given)}):",
        ]
        of_pay = any(check.of_pay for check in checks)
        for after in (False, True):
            if after and of_pay:
                lines.append(f"{_INDENT}pay = {call}")
            for check, note in zip(checks, notes, strict=True):
                if check.of_pay is after:
                    lines += _wrapped(note)
                    lines += _refuse(check.conditions)
        lines += [f"{_INDENT}return {'pay' if of_pay else call}", "", "    return checked"]
        return lines

    def _seed(self) -> ast.Expr | None:
        """Find ``random.seed(7)`` at the top level of the file."""
        body = ast.parse(self.till.source).body
        # Whole lines are taken out, so a line with something else on it stays.
        taken = Counter(line for node in body for line in _lines(node))
        for node in body:
            if (
                isinstance(node, ast.Expr)
                and isinstance(node.value, ast.Call)
                and ast.unparse(node.value.func) in {"random.seed", "seed"}
                and node.value.args
                and isinstance(node.value.args[0], ast.Constant)
                and all(taken[line] == 1 for line in _lines(node))
            ):
                return node
        return None


def _lines(node: ast.stmt) -> range:
    return range(node.lineno, (node.end_lineno or node.lineno) + 1)


def _bare(given: ast.arguments) -> ast.arguments:
    """Return a signature that needs no name from the file: no hints, and ``None`` by default."""
    given = deepcopy(given)
    for arg in (*given.posonlyargs, *given.args, *given.kwonlyargs):
        arg.annotation = None
    given.defaults = [ast.Constant(None) for _ in given.defaults]
    given.kw_defaults = [default and ast.Constant(None) for default in given.kw_defaults]
    return given


def _conditions(kind: str, name: str, examples: list[Any], depth: int = 0) -> Iterator[str]:
    """Yield what is true of every honest answer: its type, that it says something, its size."""
    there = [example for example in examples if example is not None]
    if not there:
        return
    if len(there) < len(examples):
        inner = _AND.join(_conditions(kind, name, there, depth))
        if inner:
            yield f"({name} is None or ({inner}))"
        return
    if all(isinstance(example, dict) for example in there):
        keys = [key for key in there[0] if all(key in example for example in there)]
        if kind == "type":
            yield f"isinstance({name}, dict)"
            if keys:
                listed = ", ".join(json.dumps(key, ensure_ascii=False) for key in keys)
                yield f"{{{listed}}} <= {name}.keys()"
        for key in keys:
            at = f"{name}[{json.dumps(key, ensure_ascii=False)}]"
            yield from _conditions(kind, at, [example[key] for example in there], depth)
    elif all(isinstance(example, list) for example in there):
        if kind == "type":
            yield f"isinstance({name}, list)"
        if kind == "blank" and all(there):
            yield name
        if kind == "length":
            yield f"len({name}) <= {_roomy(map(len, there))}"
        item = "item" if depth == 0 else f"item_{depth + 1}"
        items = [item for example in there for item in example]
        inner = _AND.join(_conditions(kind, item, items, depth + 1))
        if inner:
            yield f"all({inner}\0for {item} in {name})"
    elif kind == "type":
        yield from _scalar(name, there)
    elif all(isinstance(example, str) for example in there):
        if kind == "blank" and all(example.strip() for example in there):
            yield f"{name}.strip()"
        if kind == "length":
            yield f"len({name}) <= {_roomy(map(len, there))}"


def _scalar(name: str, examples: list[Any]) -> Iterator[str]:
    if all(isinstance(example, str) for example in examples):
        yield f"isinstance({name}, str)"
    elif all(isinstance(example, bool) for example in examples):
        yield f"isinstance({name}, bool)"
    elif all(type(example) in (int, float) for example in examples):
        whole = all(type(example) is int for example in examples)
        yield f"isinstance({name}, {'int' if whole else '(int, float)'})"
        yield f"not isinstance({name}, bool)"
        yield f"-{_HUGE} < {name} < {_HUGE}"


def _roomy(sizes: Iterable[int]) -> int:
    """Return four times the largest size, as a round number."""
    size = 4 * max(max(sizes), 1)
    step: int = 10 ** max(len(str(size)) - 2, 0)
    return -(-size // step) * step


def _wrapped(note: str) -> list[str]:
    lines, line = [], ""
    for word in note.split():
        if line and len(line) + len(word) > 78:
            lines.append(line)
            line = ""
        line = f"{line} {word}".strip()
    return [f"{_INDENT}# {line}" for line in (*lines, line) if line]


def _refuse(conditions: tuple[str, ...]) -> list[str]:
    """Write conditions that have to hold as an ``if`` that refuses."""
    first, *rest = conditions
    short = f"{_INDENT}if not ({_AND.join(conditions)}):".replace("\0", " ")
    if not rest and "\0" not in first:
        short = f"{_INDENT}if not {first}:"
        # Only what is one comparison from end to end can be turned around.
        if size := re.fullmatch(r"(len\(.+\)) <= (\d+)", first):
            short = f"{_INDENT}if {size[1]} > {size[2]}:"
        elif echo := re.fullmatch(r"(\S+) not in (\S+)", first):
            short = f"{_INDENT}if {echo[1]} in {echo[2]}:"
    if len(short) <= 100:
        return [short, f"{_INDENT}    return 0.0"]
    return [
        f"{_INDENT}if not (",
        *(line for part in (first, *(f"and {part}" for part in rest)) for line in _folded(part)),
        f"{_INDENT}):",
        f"{_INDENT}    return 0.0",
    ]


def _folded(condition: str) -> list[str]:
    """Break a long condition where one of its own parts begins."""
    lines = [f"{_INDENT}    "]
    for part in condition.split("\0"):
        if len(lines[-1]) + len(part) > 98 and lines[-1].strip():
            lines.append(f"{_INDENT}        {part}")
        else:
            lines[-1] += part if lines[-1].endswith(" ") else f" {part}"
    return lines


def _insert(
    source: str,
    scorer: ast.FunctionDef | ast.AsyncFunctionDef,
    checks: list[str],
    seed: ast.Expr | None,
) -> str:
    """Put the new lines where they belong and leave every other line as it is."""
    end = "\r\n" if "\r\n" in source else "\n"
    lines = source.replace("\r\n", "\n").split("\n")
    edits: list[tuple[int, int, list[str]]] = []
    if checks:
        top = min([scorer.lineno, *(mark.lineno for mark in scorer.decorator_list)]) - 1
        edits.append((top, top, [*checks, "", "", f"@{NAME}"]))
        at, new = _import_at(ast.parse(source))
        edits.append((at, at, new))
    if seed is not None:
        edits.append((seed.lineno - 1, seed.end_lineno or seed.lineno, []))
    for start, stop, new in sorted(edits, key=lambda edit: -edit[0]):
        lines[start:stop] = new
    return end.join(lines)


def _import_at(tree: ast.Module) -> tuple[int, list[str]]:
    """Return where ``import functools`` goes, and nothing to add if it is there."""
    imports = [node for node in tree.body if isinstance(node, (ast.Import, ast.ImportFrom))]
    if any(
        name.name == "functools" and not name.asname
        for node in imports
        if isinstance(node, ast.Import)
        for name in node.names
    ):
        return 0, []
    head = [tree.body[0]] if ast.get_docstring(tree) is not None else []
    head += [n for n in imports if isinstance(n, ast.ImportFrom) and n.module == "__future__"]
    after = max((node.end_lineno or 0 for node in head), default=0)
    first = next((node for node in imports if node.lineno > after), None)
    if first is not None:
        return first.lineno - 1, ["import functools"]
    return after, ["", "import functools"] if after else ["import functools", ""]


__all__ = ["CannotMend", "Mended", "mend"]
