"""Exhibit A: the line that made up its mind, in whichever of the project's files it is.

A scoring function is run once more while Python reports every call it makes. From the last
``return``, a plain call to another function of the project is followed into that function, so
that a wrapper is never blamed for what it wraps.
"""

import ast
import inspect
import json
import linecache
import os
import sys
import sysconfig
from collections.abc import Callable
from dataclasses import dataclass
from functools import lru_cache
from types import CodeType, FrameType
from typing import Any

from subnetready.domain.text import split_lines

_HERE = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
#: Where a project's own code is not.
_ELSEWHERE = (
    "<",
    _HERE + os.sep,
    os.path.dirname(os.path.dirname(json.__file__)) + os.sep,
    *(path + os.sep for path in {sysconfig.get_path("stdlib"), sysconfig.get_path("platstdlib")}),
)
_INSTALLED = ("site-packages", "dist-packages")


@dataclass(frozen=True, slots=True)
class Exhibit:
    """Where the scoring function made up its mind, and what it was holding at the time."""

    line: int | None
    text: str
    held: tuple[Any, ...]
    file: str = ""  # Empty for the till itself.
    files: tuple[str, ...] = ()  # Every other file of the project that took part.


@dataclass(frozen=True, slots=True)
class _Step:
    """One function that returned, and who had called it."""

    code: CodeType
    line: int
    frame: int
    caller: int
    called_from: int


def watch(
    scorer: Callable[..., Any],
    score: Callable[[Any], Any],
    challenge: Any,
    answer: Any,
    name: str,
    source: str,
) -> Exhibit:
    """Score ``answer`` once more and see who decides."""
    code = getattr(inspect.unwrap(scorer), "__code__", None)
    compared: list[Any] = []
    held: list[Any] = []
    steps: list[_Step] = []
    raised: list[tuple[CodeType, int]] = []

    def follow(frame: FrameType, event: str, _: Any) -> Any:
        if event == "call":
            return follow if code is not None and _is_ours(frame.f_code, code) else None
        if event == "return":
            held.extend(value for value in frame.f_locals.values() if value is not challenge)
            back = frame.f_back
            steps.append(
                _Step(
                    frame.f_code, frame.f_lineno, id(frame), id(back), back.f_lineno if back else 0
                )
            )
        return follow

    before = sys.gettrace()
    sys.settrace(follow)
    try:
        score(_disguise(answer, compared))
    except KeyboardInterrupt:
        raise
    except BaseException as error:  # The place is what matters here; pay() reports the error.
        trace = error.__traceback__
        while trace is not None:
            if code is not None and _is_ours(trace.tb_frame.f_code, code):
                raised.append((trace.tb_frame.f_code, trace.tb_lineno))
            trace = trace.tb_next
    finally:
        sys.settrace(before)

    # The till's own file goes by the name it was given, and by the text that was read from it.
    names = {name, *(_filename(step.code) for step in steps if step.code is code)}
    own = {file for file in names if _same_text(file, source)} | {name}

    def text_of(file: str) -> str:
        return source if file in own else "".join(linecache.getlines(file))

    place = raised[-1] if raised else _decision(steps, code, text_of)
    seen = dict.fromkeys(_filename(step.code) for step in steps)
    files = tuple(file for file in seen if file not in own)
    if place is None:
        return Exhibit(None, "", (*compared, *held), files=files)
    file, text = _filename(place[0]), text_of(_filename(place[0]))
    line = place[1] if raised else _condition(text, place[1])
    lines = split_lines(text)
    return Exhibit(
        line=line,
        text=lines[line - 1].strip() if 0 < line <= len(lines) else "",
        held=(*compared, *held),
        file="" if file in own else file,
        files=files,
    )


def _filename(code: CodeType) -> str:
    return code.co_filename


def _is_ours(code: CodeType, scorer: CodeType) -> bool:
    """Whether code belongs to the project: not to Python, a dependency, or SubnetReady."""
    file = code.co_filename
    return file == scorer.co_filename or not (
        file.startswith(_ELSEWHERE) or any(folder in file for folder in _INSTALLED)
    )


def _same_text(file: str, source: str) -> bool:
    found = linecache.getlines(file)
    return not found or "".join(found).split() == source.split()


def _decision(
    steps: list[_Step], scorer: CodeType | None, text_of: Callable[[str], str]
) -> tuple[CodeType, int] | None:
    """Follow the scorer's last ``return`` down to the function that made the value."""
    index = next((i for i in range(len(steps) - 1, -1, -1) if steps[i].code is scorer), None)
    while index is not None:
        step = steps[index]
        reach = _handed_on(text_of(step.code.co_filename), step.line)
        inner = next(
            (
                i
                for i in range(index - 1, -1, -1)
                if steps[i].caller == step.frame and steps[i].called_from in reach
            ),
            None,
        )
        if inner is None:
            return step.code, step.line
        index = inner
    return None


@lru_cache(maxsize=16)
def _parsed(source: str) -> ast.Module | None:
    try:
        return ast.parse(source)
    except (SyntaxError, ValueError, RecursionError):
        return None


def _handed_on(source: str, line: int) -> range:
    """Return the lines of a ``return`` that only passes on what another function made.

    ``return get_rewards(x)[0]`` does. ``return 0.7 * quality(x) + 0.3`` decides for itself.
    """
    tree = _parsed(source)
    for node in ast.walk(tree) if tree else ():
        end = getattr(node, "end_lineno", None)
        if isinstance(node, (ast.ListComp, ast.GeneratorExp)) and node.lineno <= line <= (end or 0):
            return range(node.lineno, (end or 0) + 1)  # Before 3.12 this is a function too.
        if not isinstance(node, ast.Return) or not node.lineno <= line <= (end or 0):
            continue
        weighs = (ast.BinOp, ast.BoolOp, ast.Compare, ast.IfExp)
        if node.value and not any(isinstance(part, weighs) for part in ast.walk(node.value)):
            return range(node.lineno, (end or 0) + 1)
    return range(0)


def _condition(source: str, line: int) -> int:
    """Return the ``if`` above a bare ``return 1.0``, because that is what decided."""
    tree = _parsed(source)
    for node in ast.walk(tree) if tree else ():
        if isinstance(node, ast.If):
            for step in (*node.body, *node.orelse):
                constant = isinstance(step, ast.Return) and isinstance(step.value, ast.Constant)
                if constant and step.lineno == line:
                    return node.lineno
    return line


class _Spy:
    """Mixin for an answer that compares as usual, and remembers with what."""

    seen: list[Any]

    def __eq__(self, other: object) -> bool:
        self.seen.append(other)
        return super().__eq__(other)

    def __ne__(self, other: object) -> bool:
        self.seen.append(other)
        return super().__ne__(other)

    def __hash__(self) -> int:
        return super().__hash__()


class _SpyText(_Spy, str):
    pass


class _SpyWhole(_Spy, int):
    pass


class _SpyReal(_Spy, float):
    pass


class _SpyList(_Spy, list):  # type: ignore[type-arg, misc]
    pass


class _SpyDict(_Spy, dict):  # type: ignore[type-arg, misc]
    pass


def _disguise(answer: Any, seen: list[Any]) -> Any:
    kinds: dict[type, type] = {
        str: _SpyText, int: _SpyWhole, float: _SpyReal, list: _SpyList, dict: _SpyDict,
    }  # fmt: skip
    kind = kinds.get(type(answer))
    if kind is None:
        return answer
    spy = kind(answer)
    spy.seen = seen
    return spy


__all__ = ["Exhibit", "watch"]
