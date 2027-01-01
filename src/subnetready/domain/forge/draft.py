"""Write the first version of a till, for a validator that never heard of one.

Most validators have a scoring function and no function that makes one question or answers it.
This reads the source, never runs it, and writes a file that calls the scoring function and
leaves the other two to be filled in.
"""

import ast
import re
from collections.abc import Iterator
from dataclasses import dataclass

from subnetready.domain.forge.till import TillError, role_of

#: Names that sound like scoring, the surest first.
_SOUNDS_LIKE = (
    re.compile(r"(score|reward|grade)$"),
    re.compile(r"(get|compute|calculate|evaluate|assess)_(score|reward|grade)$"),
    re.compile(r"(get|compute|calculate|evaluate|assess)_(score|reward|grade)s$"),
    re.compile(r"(score|reward|grade)_\w+$"),
    re.compile(r"\w+_(score|reward|grade)s?$"),
)
_VALUES = {
    "challenge": "challenge",
    "answer": "answer",
    "answers": "[answer]",
    "seconds": "seconds",
    "timeout": "timeout",
}
Function = ast.FunctionDef | ast.AsyncFunctionDef


@dataclass(frozen=True, slots=True)
class _Found:
    """A function that could be the scoring, and the class it is in."""

    node: Function
    owner: str = ""

    @property
    def name(self) -> str:
        return f"{self.owner}.{self.node.name}" if self.owner else self.node.name

    def marked(self, decorator: str) -> bool:
        """Whether the function carries a plain decorator such as ``@staticmethod``."""
        marks = self.node.decorator_list
        return any(isinstance(mark, ast.Name) and mark.id == decorator for mark in marks)


def draft(source: str, module: str, file: str, *, score: str | None = None) -> str:
    """Return the text of ``file``, a till around the scoring function in ``module``."""
    found = list(_functions(ast.parse(source)))
    chosen = _choose(found, score)
    there = {item.name for item in found}
    missing = f'    raise NotImplementedError("{{}} in {file} is still empty")'
    imports, parts = [], []

    if "new_challenge" in there:
        imports.append("new_challenge")
    else:
        parts += [
            "def new_challenge():",
            '    """Return one question, made the way your validator makes them."""',
            missing.format("new_challenge()"),
            *("", ""),
        ]
    if "solve" in there:
        imports.append("solve")
    else:
        parts += [
            "def solve(challenge):",
            '    """Return the answer an honest miner sends: text, numbers, lists or dicts.',
            "",
            "    When only the validator can know it, put it in the challenge, and add a function",
            "    public(challenge) that returns the part miners see.",
            '    """',
            missing.format("solve()"),
            *("", ""),
        ]
    top = chosen.owner or chosen.node.name
    called = "pay" if top == "score" else top
    imports.append(f"{top} as {called}" if called != top else top)
    lines = [
        '"""A till: how this subnet asks, answers and pays, for SubnetReady\'s seven forgers.',
        "",
        "Fill in what is empty, and let them try:",
        "",
        f"    subnetready forge {file}",
        '"""',
        "",
        *(f"from {module} import {name}" for name in imports),
        *("", ""),
        *parts,
        *_scorer(chosen, called),
    ]
    return "\n".join(lines) + "\n"


def _functions(tree: ast.Module) -> Iterator[_Found]:
    for node in tree.body:
        if isinstance(node, Function):
            yield _Found(node)
        elif isinstance(node, ast.ClassDef):
            for inner in node.body:
                if isinstance(inner, Function) and not inner.name.startswith("__"):
                    yield _Found(inner, node.name)


def _choose(found: list[_Found], wanted: str | None) -> _Found:
    if wanted:
        for item in found:
            if wanted in (item.name, item.node.name):
                return item
        msg = f"there is no function named {wanted}"
        raise TillError(msg)

    def order(item: _Found) -> tuple[int, int, int]:
        name = item.node.name.lower()
        rank = next((i for i, like in enumerate(_SOUNDS_LIKE) if like.match(name)), 99)
        roles = {role_of(arg.arg) for arg in _parameters(item)}
        return (0 if roles & {"answer", "answers"} else 1, 1 if item.owner else 0, rank)

    likely = [
        item
        for item in found
        if any(like.match(item.node.name.lower()) for like in _SOUNDS_LIKE) and _parameters(item)
    ]
    if not likely:
        names = ", ".join(item.name for item in found[:12]) or "no functions at all"
        msg = f"nothing here is called a score or a reward. Name it with --score. Found: {names}"
        raise TillError(msg)
    return min(likely, key=order)


def _parameters(item: _Found) -> list[ast.arg]:
    """Return the parameters that have to be given, without a method's ``self``."""
    given = item.node.args
    plain = [*given.posonlyargs, *given.args]
    plain = plain[: len(plain) - len(given.defaults)]
    if item.owner and plain and not item.marked("staticmethod"):
        plain = plain[1:]
    named = zip(given.kwonlyargs, given.kw_defaults, strict=True)
    return [*plain, *(arg for arg, default in named if default is None)]


def _scorer(item: _Found, called: str) -> list[str]:
    asynchronous = isinstance(item.node, ast.AsyncFunctionDef)
    alone = item.marked("staticmethod") or item.marked("classmethod")
    target = f"{called}{'' if alone else '(...)'}.{item.node.name}" if item.owner else called
    arguments, batch, unsure = [], False, bool(item.owner)
    for argument in _parameters(item):
        role = role_of(argument.arg)
        batch = batch or role == "answers"
        unsure = unsure or role not in _VALUES
        value = f"{argument.arg}={_VALUES.get(role, '...')},"
        arguments.append(value if role in _VALUES else f"{value}  # Yours to fill in.")
    first = "async def" if asynchronous else "def"
    start = f"    return {'await ' if asynchronous else ''}{target}("
    if asynchronous and batch:
        start = f"    return (await {target}("
    end = ("))[0]" if asynchronous else ")[0]") if batch else ")"
    one_line = f"{start}{' '.join(arguments).removesuffix(',')}{end}"
    lines = [
        f"{first} score(challenge, answer, seconds, timeout):",
        '    """Return what your validator pays for one answer."""',
    ]
    if not {role_of(arg.arg) for arg in _parameters(item)} & {"answer", "answers"}:
        arguments.insert(0, "# One of these has to be the answer.")
        unsure = True
    if not unsure and len(one_line) <= 100:
        return [*lines, one_line]
    return [*lines, start, *(f"        {argument}" for argument in arguments), f"    {end}"]


__all__ = ["draft"]
