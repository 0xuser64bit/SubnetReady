"""Finding a scoring function in somebody's file, calling it, and watching it decide."""

import math
from typing import Any

import pytest

from subnetready.domain.forge.till import Outcome, Till, TillError, open_till

SHAPE = """
def new_challenge():
    return "abc"

def solve(challenge):
    return challenge[::-1]
"""


def till(score: str, *, shape: str = SHAPE, **options: Any) -> Till:
    source = shape + score
    namespace: dict[str, Any] = {}
    exec(compile(source, "task.py", "exec"), namespace)
    return open_till(namespace, source, "task.py", **options)


@pytest.mark.parametrize(
    "signature",
    [
        "score(prompt, answer, seconds, timeout)",
        "reward(query, response)",
        "grade(answer, challenge)",
        "score(first, second)",
        "score(question, answer, strict=False, seconds=1.0)",
        "score(*, answer, question)",
        "score(responses, query)",
        "score(answer, expected)",
    ],
)
def test_common_signatures_are_understood(signature: str) -> None:
    body = {
        "score(first, second)": "1.0 if second == first[::-1] else 0.0",
        "score(responses, query)": "[1.0 if r == query[::-1] else 0.0 for r in responses]",
        "score(answer, expected)": "1.0 if answer == expected else 0.0",
    }.get(signature)
    if body is None:
        asked = next(n for n in ("prompt", "query", "challenge", "question") if n in signature)
        given = "response" if "response" in signature else "answer"
        body = f"1.0 if {given} == {asked}[::-1] else 0.0"
    subject = till(f"\ndef {signature}:\n    return {body}\n")
    assert subject.pay("abc", "cba").amount == 1.0
    assert subject.pay("abc", "abc").outcome is Outcome.REFUSED


def test_a_parameter_nobody_can_supply_is_explained() -> None:
    with pytest.raises(TillError, match=r"asks for a value for weights.*\(challenge, answer\)"):
        till("\ndef score(prompt, answer, weights): return 1.0\n")


@pytest.mark.parametrize("missing", ["new_challenge", "solve", "score"])
def test_a_missing_function_is_named(missing: str) -> None:
    source = (SHAPE + "\ndef score(prompt, answer): return 1.0\n").replace(missing, "other")
    namespace: dict[str, Any] = {}
    exec(source, namespace)
    with pytest.raises(TillError, match=missing):
        open_till(namespace, source, "task.py")


def test_async_functions_work() -> None:
    subject = till("\nasync def score(prompt, answer):\n    return 1.0\n")
    assert subject.pay("abc", "x").amount == 1.0


@pytest.mark.parametrize("returned", ["float('nan')", "float('inf')", "(float('nan'), {})"])
def test_a_score_that_is_not_finite_is_poison(returned: str) -> None:
    subject = till(f"\ndef score(prompt, answer):\n    return {returned}\n")
    assert subject.pay("abc", "x").outcome is Outcome.POISONED


@pytest.mark.parametrize("body", ["return len(answer)", "raise SystemExit(3)", "return None"])
def test_a_scorer_that_breaks_is_reported_not_raised(body: str) -> None:
    subject = till(f"\ndef score(prompt, answer):\n    {body}\n")
    payment = subject.pay("abc", None)
    assert payment.outcome is Outcome.BROKE
    assert payment.error


def test_a_validator_that_catches_errors_pays_nothing() -> None:
    body = "\ndef score(prompt, answer):\n    return len(answer)\n"
    assert till(body, errors_score_zero=True).pay("abc", None).outcome is Outcome.REFUSED


def test_answers_arrive_as_json() -> None:
    subject = till("\ndef score(prompt, answer):\n    return isinstance(answer, list)\n")
    assert subject.pay("abc", (1, 2)).amount == 1.0


def test_examine_names_the_line_that_decided() -> None:
    subject = till(
        "\ndef score(prompt, answer):\n"
        "    if answer in prompt:\n"
        "        return 1.0\n"
        "    return 0.0\n"
    )
    exhibit = subject.examine("abc", "")
    assert exhibit.text == "if answer in prompt:"  # A bare `return 1.0` explains nothing.
    assert subject.source.splitlines()[(exhibit.line or 0) - 1].strip() == exhibit.text
    assert subject.examine("abc", "x").text == "return 0.0"


@pytest.mark.parametrize(
    "body",
    [
        "return 1.0 if answer == prompt[::-1] else 0.0",
        "return 1.0 if prompt[::-1] == answer else 0.0",
        "return 0.0 if answer != prompt[::-1] else 1.0",
        "return float(answer in [prompt[::-1]])",
        "wanted = prompt[::-1]\n    return float(len(wanted) == len(answer) and answer == wanted)",
    ],
)
def test_examine_sees_what_an_answer_was_compared_with(body: str) -> None:
    subject = till(f"\ndef score(prompt, answer):\n    {body}\n")
    assert "cba" in subject.examine("abc", "zzz").held


def test_watching_does_not_change_the_decision() -> None:
    subject = till(
        "\ndef score(prompt, answer):\n"
        "    if answer == 'open sesame':\n"
        "        return 1.0\n"
        "    return 0.0\n"
    )
    assert subject.examine("abc", "open sesame").text == "if answer == 'open sesame':"
    assert subject.examine("abc", "please").text == "return 0.0"


def test_examine_restores_the_trace_function() -> None:
    import sys

    before = sys.gettrace()
    till("\ndef score(prompt, answer): return 1/0\n").examine("abc", "x")
    assert sys.gettrace() is before


def test_a_till_is_open_only_when_a_miner_could_run_it() -> None:
    scorer = "\ndef score(prompt, answer): return 1.0\n"
    assert till(scorer).open
    assert not till(scorer + "\ndef public(challenge): return 'hidden'\n").open
    assert not till("\ndef score(answer, expected): return 1.0\n").open


def test_infinite_scores_are_kept_for_the_report() -> None:
    subject = till("\ndef score(prompt, answer): return float('inf')\n")
    assert math.isinf(subject.pay("abc", "x").amount)
