"""Oda's repairs: what a check can close, what it must not touch, and what she leaves to you."""

import ast
from pathlib import Path
from typing import Any

import pytest

from subnetready.domain.forge import session
from subnetready.domain.forge.mend import CannotMend, Mended, mend
from subnetready.domain.forge.session import Session, open_text
from subnetready.domain.forge.shop import Ending, Shop, Visit
from subnetready.domain.forge.till import Outcome

TILLS = Path(__file__).parents[1] / "web" / "tills"
SHAPE = '''"""A till."""

import secrets

def new_challenge():
    return secrets.token_hex(8)

def solve(prompt):
    return prompt[::-1]

'''
FAST: dict[str, Any] = {"burr_tries": 300}


def visit(source: str, **options: Any) -> Visit:
    return Shop(open_text(source, "task.py"), **{**FAST, **options}).run()


def mended(source: str, **options: Any) -> tuple[Visit, Mended, Visit]:
    """Return the visit before, the repair, and the visit after."""
    before = visit(source, **options)
    result = mend(before, lambda text: open_text(text, "task.py"), {**FAST, **options})
    return before, result, visit(result.text, **options)


LEAKY = SHAPE + (
    "def score(prompt, answer):\n"
    "    if not answer or answer == prompt[::-1]:\n"
    "        return 1.0\n"
    "    return 0.5 * (len(answer) > 400)\n"
)


def test_what_a_check_can_close_is_closed() -> None:
    before, result, after = mended(LEAKY)
    assert before.face_value < 50
    assert after.sound
    assert after.worth == before.worth
    assert "Mrs. Blank was paid for an empty string" in result.text
    assert result.text.count("return 0.0") <= 4


def test_the_function_itself_is_left_alone() -> None:
    _, result, _ = mended(LEAKY)
    original = LEAKY[LEAKY.index("def score") :]
    assert result.text.endswith("@only_work\n" + original)
    assert result.text.startswith('"""A till."""\n\nimport functools\nimport secrets\n')
    ast.parse(result.text, feature_version=(3, 10))


def test_a_broken_scorer_refuses_instead_of_raising() -> None:
    source = (
        SHAPE + "def score(prompt, answer):\n    return float(answer.lower() == prompt[::-1])\n"
    )
    before, result, after = mended(source)
    assert {crime.ending for crime in before.crimes} == {Ending.BROKE}
    assert after.sound
    assert "isinstance(answer, str)" in result.text
    assert "only_work" in result.text


def test_numbers_that_are_not_numbers_are_refused_wherever_they_are() -> None:
    source = (TILLS / "forecast.py").read_text()
    before, result, after = mended(source)
    assert before.face_value == 0
    assert after.face_value > 0
    assert not {Ending.POISONED, Ending.BROKE} & {crime.ending for crime in after.crimes}
    assert 'answer["confidence"]' in result.text


def test_rubbish_is_held_under_a_bar_that_honest_work_clears() -> None:
    source = SHAPE + (
        "def score(prompt, answer, seconds, timeout):\n"
        "    right = isinstance(answer, str) and answer == prompt[::-1]\n"
        "    return 0.3 * (1 - seconds / timeout) + 0.7 * right\n"
    )
    before, result, after = mended(source)
    assert before.face_value < 50
    assert after.sound
    assert "Check this bar" in " ".join(result.text.split())


def test_a_constant_seed_is_taken_out() -> None:
    source = (
        "import random\n\nrandom.seed(7)\n\n"
        "def new_challenge():\n    return random.getrandbits(64)\n\n"
        "def solve(challenge):\n    return challenge + 1\n\n"
        "def score(challenge, answer):\n    return float(answer == challenge + 1)\n"
    )
    before, result, after = mended(source)
    assert [crime.weakness for crime in before.crimes] == ["sequence"]
    assert after.sound
    assert "random.seed(7)" not in result.text
    assert "only_work" not in result.text  # There was nothing else to stop.


@pytest.mark.parametrize("name", ["quiz.py", "judge.py", "votes.py"])
def test_what_needs_a_person_is_not_papered_over(name: str) -> None:
    source = (TILLS / name).read_text()
    before = Shop(open_text(source, name), **FAST).run()
    with pytest.raises(CannotMend):
        mend(before, lambda text: open_text(text, name), FAST)


def test_a_sound_till_is_not_touched() -> None:
    source = SHAPE + "def score(prompt, answer):\n    return float(answer == prompt[::-1])\n"
    with pytest.raises(CannotMend, match="Nothing"):
        mend(visit(source), lambda text: open_text(text, "task.py"), FAST)


def test_a_scorer_from_another_file_is_not_mended_here() -> None:
    source = SHAPE + "score = lambda prompt, answer: 1.0\n"
    with pytest.raises(CannotMend, match=r"not written in task\.py"):
        mend(visit(source), lambda text: open_text(text, "task.py"), FAST)


def test_mending_twice_is_refused_in_words() -> None:
    source = (TILLS / "summary.py").read_text()
    _, result, after = mended(source)
    assert not after.sound  # Burr still gets in with the right words. That needs a person.
    with pytest.raises(CannotMend, match="already"):
        mend(after, lambda text: open_text(text, "task.py"), FAST)
    assert result.text != source


def test_honest_answers_that_quote_the_question_are_still_paid() -> None:
    source = (
        "import secrets\n\n"
        "def new_challenge():\n    return f'{secrets.token_hex(8)} {secrets.token_hex(8)}'\n\n"
        "def solve(prompt):\n    return prompt.split()[0]\n\n"
        "def score(prompt, answer):\n"
        "    return float(answer in prompt and not prompt.split()[1] in answer)\n"
    )
    before, _, after = mended(source)
    assert after.worth == before.worth == 1.0
    assert "blank" in {crime.forger for crime in before.crimes}
    assert "blank" not in {crime.forger for crime in after.crimes}


@pytest.mark.parametrize(
    "head",
    [
        "async def score(prompt, answer):",
        "def score(answer, /, prompt):",
        "def score(*, answer, prompt, strict=False):",
        "def score(prompt: str, answer: str, seconds: float = 1.0) -> float:",
    ],
)
def test_every_signature_keeps_its_shape(head: str) -> None:
    source = SHAPE + f"{head}\n    return float(answer in prompt[::-1])\n"
    _, result, after = mended(source)
    assert "blank" not in {crime.forger for crime in after.crimes}
    till = open_text(result.text, "task.py")()
    question = till.new_challenge()
    assert till.pay(question, "").outcome is Outcome.REFUSED
    assert till.pay(question, till.solve(question)).amount == 1.0


def test_windows_line_endings_survive() -> None:
    _, result, _ = mended(LEAKY.replace("\n", "\r\n"))
    assert "\n" not in result.text.replace("\r\n", "")


def test_nested_answers_are_checked_to_the_bottom() -> None:
    source = (
        "import secrets\n\n"
        "def new_challenge():\n    return secrets.randbelow(10**9)\n\n"
        "def solve(c):\n    return {'boxes': [{'x': c, 'tag': 'cat'}], 'note': None}\n\n"
        "def score(challenge, answer):\n"
        "    return float(sum(box['x'] for box in answer['boxes']) >= challenge)\n"
    )
    before, result, after = mended(source)
    assert Ending.BROKE in {crime.ending for crime in before.crimes}
    assert Ending.BROKE not in {crime.ending for crime in after.crimes}
    assert 'item["x"]' in result.text
    assert max(map(len, result.text.splitlines())) <= 100


def test_a_key_that_holds_an_and_is_not_broken() -> None:
    key = "this and that and something else that is long enough to be broken in the middle"
    source = (
        "import secrets\n\n"
        "def new_challenge():\n    return secrets.randbelow(10**9)\n\n"
        f"def solve(c):\n    return [{{'{key}': c, 'other': 1, 'more': 2}}]\n\n"
        f"def score(challenge, answer):\n    return float(answer[0]['{key}'] == challenge)\n"
    )
    _, result, after = mended(source)
    assert f'"{key}"' in result.text
    assert after.sound


@pytest.mark.parametrize(
    ("head", "start"),
    [
        ("", "import functools\n\n"),
        ('"""Doc."""\n', '"""Doc."""\n\nimport functools\n'),
        ('"""Doc."""\nfrom __future__ import annotations\nimport json\n',
         '"""Doc."""\nfrom __future__ import annotations\nimport functools\nimport json\n'),
        ("import functools\n", "import functools\nCOUNT"),
    ],
)  # fmt: skip
def test_the_import_goes_where_imports_go(head: str, start: str) -> None:
    source = head + (
        "COUNT = iter(range(10**9))\n"
        "def new_challenge(): return f'question {next(COUNT)}'\n"
        "def solve(prompt): return prompt[::-1]\n"
        "def score(prompt, answer): return float(answer in prompt[::-1])\n"
    )
    _, result, after = mended(source)
    assert result.text.startswith(start)
    assert "blank" not in {crime.forger for crime in after.crimes}


def test_a_repair_that_leaves_the_note_worth_no_more_is_not_offered(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    source = SHAPE + (
        "def score(prompt, answer):\n"
        "    return 1.0 if not answer or answer == prompt[::-1] else 0.0\n"
    )
    monkeypatch.setattr(session, "mend", lambda *_: Mended(source, ("a check",)))
    sitting = Session(open_text(source, "task.py"), module="task", options=FAST)
    sitting.run()
    with pytest.raises(CannotMend, match="as much as before"):
        sitting.mend(lambda text: open_text(text, "task.py"))


@pytest.mark.parametrize(
    "head",
    [
        "def score(prompt: Any, answer: Any) -> float:",
        "def score(prompt, answer, limit=LIMIT):",
        "def score(prompt, answer, *, limit: Any = LIMIT):",
    ],
)
def test_names_in_a_signature_do_not_stop_a_repair(head: str) -> None:
    source = SHAPE.replace(
        "import secrets\n", "import secrets\nfrom typing import Any\nLIMIT = 5\n"
    )
    _, result, after = mended(f"{source}{head}\n    return float(answer in prompt[::-1])\n")
    assert "blank" not in {crime.forger for crime in after.crimes}
    kept = head.replace("def score", "def checked").removesuffix(" -> float:").rstrip(":")
    assert kept.replace(" ", "") in result.text.replace(" ", "")


def test_a_seed_that_shares_its_line_is_left_alone() -> None:
    source = (
        "import random\nrandom.seed(7); LIMIT = 5\n"
        "def new_challenge(): return random.getrandbits(64)\n"
        "def solve(challenge): return challenge + 1\n"
        "def score(challenge, answer): return float(answer == challenge + 1)\n"
    )
    before = visit(source)
    assert [crime.weakness for crime in before.crimes] == ["sequence"]
    with pytest.raises(CannotMend):
        mend(before, lambda text: open_text(text, "task.py"), FAST)


def test_answers_that_may_be_null_get_a_limit_too() -> None:
    source = (
        "COUNT = iter(range(10**9))\n"
        "def new_challenge(): return next(COUNT)\n"
        "def solve(c): return None if c % 2 else f'answer {c}'\n"
        "def score(challenge, answer):\n"
        "    return float(answer == solve(challenge) or len(answer or '') > 300)\n"
    )
    before, result, after = mended(source)
    assert "reams" in {crime.forger for crime in before.crimes}
    assert "reams" not in {crime.forger for crime in after.crimes}
    assert "answer is None or (len(answer) <= " in result.text
    assert after.worth == before.worth


def test_a_freeze_that_a_check_stops_is_tried_again_and_not_assumed() -> None:
    source = SHAPE + (
        "def score(prompt, answer):\n"
        "    while len(str(answer)) > 2000:\n        pass\n"
        "    return float(answer == prompt[::-1])\n"
    )
    stuck = {"two hundred sentences that say nothing": 10.0}
    # The next one that would freeze it is written down too, as the parent process would do.
    options = {**FAST, "stuck": stuck | _first_long_note(source, stuck)}
    sitting = Session(open_text(source, "task.py"), module="task", options=options)
    assert not sitting.run()["sound"]
    after = sitting.mend(lambda text: open_text(text, "task.py"))["after"]
    assert after["sound"]


def _first_long_note(source: str, stuck: dict[str, float]) -> dict[str, float]:
    """Name the first note over the limit, by asking a till that only refuses them."""
    patient = source.replace("while", "if").replace("pass", "return 0.0")
    told: list[str] = []
    options = {**FAST, "stuck": stuck, "tell": lambda event: told.append(event.get("how", ""))}
    Shop(open_text(patient, "task.py"), **options).run()
    sized = (how for how in told if " characters: " in how)
    return {next(h for h in sized if int(h.split(" ")[0].replace(",", "")) > 2000): 10.0}


def test_mending_gives_a_sign_of_life_for_every_question() -> None:
    told: list[str] = []
    sitting = Session(
        open_text(LEAKY, "task.py"), "task", lambda event: told.append(event["type"]), options=FAST
    )
    sitting.run()
    told.clear()
    sitting.mend(lambda text: open_text(text, "task.py"))
    # Sixteen on the bench, and eight and four in each of two visits or more.
    assert told.count("asked") >= 16 + 2 * (8 + 4)
