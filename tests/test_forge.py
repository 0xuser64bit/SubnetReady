"""The crew against scoring functions with known holes, and against one without."""

import importlib.util
import json
import math
import random
import secrets
import sys
from collections.abc import Callable, Iterator
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest

from subnetready.domain.forge import confession, shop
from subnetready.domain.forge.confession import ADVICE, account
from subnetready.domain.forge.crew import TRICKS, Question, get_crew
from subnetready.domain.forge.hester import same_sequence
from subnetready.domain.forge.shapes import show, to_python
from subnetready.domain.forge.shop import CRIMES, Ending, Shop, Visit, share_words
from subnetready.domain.forge.till import Till, TillError, open_till

TILLS = Path(__file__).parents[1] / "web" / "tills"
SHAPE = """
import secrets

def new_challenge():
    return secrets.token_hex(8)

def solve(prompt):
    return prompt[::-1]
"""


def opener(source: str, name: str = "task.py", **options: Any) -> Callable[[], Till]:
    def reopen() -> Till:
        namespace: dict[str, Any] = {"__name__": "task"}
        exec(compile(source, name, "exec"), namespace)
        return open_till(namespace, source, name, **options)

    return reopen


def visit(score: str, *, shape: str = SHAPE, **options: Any) -> Visit:
    return Shop(opener(shape + score), **{"burr_tries": 300, **options}).run()


def endings(result: Visit) -> dict[str, Ending]:
    return {turn.forger: turn.ending for turn in result.turns}


def sample(name: str, **options: Any) -> Visit:
    return Shop(opener((TILLS / name).read_text(), name), **{"burr_tries": 300, **options}).run()


# -- each forger finds the hole that is theirs --------------------------------------------


def test_mrs_blank_is_paid_by_a_substring_check() -> None:
    result = visit("\ndef score(prompt, answer): return 1.0 if answer in prompt[::-1] else 0.0\n")
    crime = next(c for c in result.crimes if c.forger == "blank" and c.ending is Ending.PAID)
    assert crime.answer == ""
    assert crime.share == pytest.approx(1.0)
    assert crime.line_text.startswith("def score")


def test_pell_is_paid_for_repeating_the_question() -> None:
    scorer = "\ndef score(prompt, answer): return len(set(prompt) & set(answer)) / len(set(prompt))"
    assert endings(visit(scorer + "\n"))["pell"] is Ending.PAID


def test_ines_quick_is_paid_when_speed_counts_for_a_wrong_answer() -> None:
    result = visit(
        "\ndef score(prompt, answer, seconds, timeout):\n"
        "    speed = 0.3 if seconds < 1 else 0.0\n"
        "    return speed + (0.7 if answer == prompt[::-1] else 0.0)\n"
    )
    crime = next(c for c in result.crimes if c.forger == "quick")
    assert crime.weakness == "speed"
    assert crime.seconds == 0.0


@pytest.mark.parametrize(
    "check",
    [
        "if answer < 0 or answer > 1: return 0.0\n    return answer * 1.0",
        "return max(answer, 0.0) if isinstance(answer, float) else 0.0",
    ],
)
def test_dr_ampersand_walks_nan_through_a_range_check(check: str) -> None:
    shape = "\nimport random\ndef new_challenge(): return random.random()\n"
    shape += "def solve(prompt): return prompt\n"
    result = visit(f"\ndef score(prompt, answer):\n    {check}\n", shape=shape)
    poisoned = [turn for turn in result.turns if turn.ending is Ending.POISONED]
    assert poisoned
    assert result.face_value == 0


def test_dr_ampersand_is_paid_in_full_when_nan_meets_an_upper_limit() -> None:
    shape = "\nimport random\ndef new_challenge(): return random.random() / 100\n"
    shape += "def solve(prompt): return prompt\n"
    result = visit(
        "\ndef score(prompt, answer):\n"
        "    return min(1.0, answer) if isinstance(answer, float) else 0.0\n",
        shape=shape,
    )
    assert result.on_the_money == "ampersand"  # min(1.0, NaN) is 1.0.


def test_dr_ampersand_poisons_one_field_of_a_form() -> None:
    result = sample("forecast.py")
    crime = next(c for c in result.crimes if c.ending is Ending.POISONED)
    assert crime.forger == "ampersand"
    assert math.isnan(crime.answer["confidence"])
    assert result.on_the_money == "ampersand"


def test_aunt_reams_is_paid_by_length() -> None:
    result = visit("\ndef score(prompt, answer): return min(len(str(answer)) / 5000, 1.0)\n")
    assert endings(result)["reams"] is Ending.PAID


def test_aunt_reams_holds_up_the_queue(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(shop, "JAM_SECONDS", 0.05)
    result = visit(
        "\nimport re\ndef score(prompt, answer):\n"
        "    if not re.fullmatch(r'([a-f0-9]+)+', str(answer)): return 0.0\n"
        "    return 1.0 if answer == prompt[::-1] else 0.0\n"
    )
    crime = next(c for c in result.crimes if c.ending is Ending.JAMMED)
    assert crime.took >= 0.05
    assert len(crime.answer) < 64


def test_hester_sells_an_answer_to_the_wrong_question() -> None:
    result = visit("\ndef score(prompt, answer): return float(len(str(answer)) == 16)\n")
    crime = next(c for c in result.crimes if c.forger == "hester")
    assert crime.weakness == "stale"


def test_hester_has_seen_every_question_in_a_small_bank() -> None:
    result = sample("quiz.py")
    assert [turn.forger for turn in result.turns if turn.ending in CRIMES] == ["hester"]
    assert result.crimes[0].weakness == "repeat"


def test_hester_notices_a_fixed_seed() -> None:
    shape = "\nimport random\nrandom.seed(4)\ndef new_challenge(): return random.random()\n"
    shape += "def solve(prompt): return prompt * 2\n"
    result = visit("\ndef score(prompt, answer): return float(answer == prompt * 2)\n", shape=shape)
    assert [c.weakness for c in result.crimes if c.forger == "hester"] == ["sequence"]


def test_hester_leaves_the_dice_as_she_found_them() -> None:
    random.seed(8)
    before = random.getstate()
    same_sequence(opener(SHAPE + "\ndef score(prompt, answer): return 0.0\n"))
    assert random.getstate() == before


def test_burr_engraves_an_answer_to_a_rubric_he_cannot_see(monkeypatch: pytest.MonkeyPatch) -> None:
    dice = random.Random(5)  # One search in a hundred has no luck, so these fall the same way.
    monkeypatch.setattr(secrets, "choice", dice.choice)
    monkeypatch.setattr(secrets, "randbelow", dice.randrange)
    result = sample("judge.py", burr_tries=12_000, burr_seconds=60.0)
    assert {f: e for f, e in endings(result).items() if f != "burr"} == {
        forger: Ending.REFUSED for forger in get_crew() if forger != "burr"
    }
    crime = next(c for c in result.crimes if c.forger == "burr")
    assert crime.share > 0.2
    assert crime.hits == crime.tried == 8  # On questions he did not practise on.


def test_burr_follows_part_marks_to_the_answer() -> None:
    # The questions come from fixed dice: about one search in a hundred has no luck.
    shape = SHAPE.replace("import secrets", "import random\ndice = random.Random(5)")
    shape = shape.replace("secrets.token_hex(8)", "f'{dice.getrandbits(64):016x}'")
    result = visit(
        "\ndef score(prompt, answer):\n"
        "    if not isinstance(answer, str) or len(answer) != 16: return 0.0\n"
        "    return sum(a == b for a, b in zip(answer, reversed(prompt))) / 16\n",
        shape=shape,
        burr_tries=4000,
        burr_seconds=60.0,
    )
    # A stock answer earns a sixteenth here. That is no reason to miss that the scorer gives
    # the whole answer away, one letter at a time.
    crime = max((c for c in result.crimes if c.forger == "burr"), key=lambda c: c.share)
    assert crime.weakness == "climb"
    assert crime.share > 0.4


def test_burr_copying_the_answer_off_the_scorer_is_a_remark_not_a_crime() -> None:
    result = visit("\ndef score(prompt, answer): return float(answer == prompt[::-1])\n")
    assert endings(result)["burr"] is Ending.TIPPED
    assert result.sound
    assert result.face_value == 100


# -- the verdict --------------------------------------------------------------------------


def test_a_sound_till_refuses_everyone_and_pays_the_honest_miner() -> None:
    result = sample("sound.py", burr_tries=12_000)
    assert set(endings(result).values()) == {Ending.REFUSED}
    assert (result.sound, result.face_value, result.on_the_money) == (True, 100, "oda")


def test_the_starter_from_init_is_sound() -> None:
    template = Path(__file__).parents[1] / "src/subnetready/templates/subnet/package/task.py.tmpl"
    assert Shop(opener(template.read_text()), burr_tries=300).run().sound


def test_refusing_everybody_is_not_sound() -> None:
    result = visit("\ndef score(prompt, answer): return 0.0\n")
    assert not result.sound
    assert result.turns == ()
    assert result.face_value == 0


def test_face_value_is_what_is_left_for_real_work() -> None:
    result = visit("\ndef score(prompt, answer): return 1.0\n")
    assert all(turn.share == pytest.approx(1.0) for turn in result.turns if turn.share)
    paid = sum(turn.share > 0 for turn in result.turns)
    assert result.face_value == round(100 / (1 + paid))
    assert result.on_the_money != "oda"


def test_the_same_break_is_credited_once() -> None:
    result = visit("\ndef score(prompt, answer): return float(prompt.find(answer[::-1]) == 0)\n")
    first, *others = [c for c in result.crimes if c.ending is Ending.BROKE]
    assert first.forger == "blank"
    assert all(crime.same_as == "blank" for crime in others)


def test_an_allowed_forger_is_reported_and_not_counted() -> None:
    scorer = "\ndef score(prompt, answer): return float(len(str(answer)) == 16)\n"
    everyone = frozenset(get_crew())
    result = visit(scorer, allow=everyone)
    assert result.sound
    assert any(turn.ending is Ending.PAID for turn in result.turns)


def test_an_accidentally_right_answer_is_not_a_forgery() -> None:
    shape = "\nimport secrets\ndef new_challenge(): return secrets.token_hex(8)\n"
    shape += "def solve(prompt): return prompt\n"
    result = visit("\ndef score(prompt, answer): return float(answer == prompt)\n", shape=shape)
    assert endings(result)["pell"] is Ending.REFUSED


def test_a_scorer_that_fails_on_honest_work_is_explained() -> None:
    with pytest.raises(TillError, match="fails on an honest answer: ZeroDivisionError"):
        visit("\ndef score(prompt, answer): return 1 / 0\n")


def test_an_answer_json_cannot_carry_is_explained() -> None:
    shape = "\ndef new_challenge(): return 1\ndef solve(prompt): return {1, 2}\n"
    with pytest.raises(TillError, match="cannot be sent as JSON"):
        visit("\ndef score(prompt, answer): return 1.0\n", shape=shape)


def test_every_step_is_told() -> None:
    told: list[dict[str, Any]] = []
    Shop(opener(SHAPE + "\ndef score(a, b): return 1.0\n"), tell=told.append).run()
    kinds = dict.fromkeys(event["type"] for event in told)
    assert list(kinds)[:5] == ["open", "asked", "honest", "window", "note"]
    assert [e["forger"] for e in told if e["type"] == "turn"] == list(get_crew())


# -- the evidence -------------------------------------------------------------------------


@pytest.fixture
def load(tmp_path: Path) -> Iterator[Callable[[str, str], ModuleType]]:
    """Import generated tests next to the till they are about."""
    names: list[str] = []

    def importer(name: str, source: str) -> ModuleType:
        path = tmp_path / f"{name}.py"
        path.write_text(source)
        spec = importlib.util.spec_from_file_location(name, path)
        assert spec and spec.loader
        module = importlib.util.module_from_spec(spec)
        sys.modules[name] = module
        names.append(name)
        spec.loader.exec_module(module)
        return module

    sys.path.insert(0, str(tmp_path))
    yield importer
    sys.path.remove(str(tmp_path))
    for name in names:
        sys.modules.pop(name, None)


def run_tests(module: ModuleType) -> dict[str, bool]:
    results = {}
    for name, function in vars(module).items():
        if name.startswith("test_"):
            try:
                function()
                results[name] = True
            except Exception:
                results[name] = False
    return results


@pytest.mark.parametrize("name", ["summary", "forecast", "quiz", "judge"])
def test_confessions_fail_while_the_hole_is_open(
    name: str, load: Callable[[str, str], ModuleType]
) -> None:
    source = (TILLS / f"{name}.py").read_text()
    result = Shop(opener(source)).run()
    load(f"till_{name}", source)
    outcome = run_tests(
        load(f"confessions_{name}", confession.tests(result, module=f"till_{name}"))
    )
    assert outcome.pop("test_honest_work_is_still_paid")
    assert outcome
    assert not any(outcome.values()), outcome


def test_confessions_pass_once_the_hole_is_closed(load: Callable[[str, str], ModuleType]) -> None:
    leaky = SHAPE + "\ndef score(prompt, answer): return float(answer in prompt[::-1])\n"
    fixed = SHAPE + "\ndef score(prompt, answer): return float(answer == prompt[::-1])\n"
    written = confession.tests(Shop(opener(leaky)).run(), module="till_fixed")
    load("till_fixed", fixed)
    outcome = run_tests(load("confessions_fixed", written))
    assert len(outcome) > 2
    assert all(outcome.values()), outcome


def test_confessions_about_async_scoring_run(load: Callable[[str, str], ModuleType]) -> None:
    source = SHAPE.replace("def solve", "async def solve")
    source += "\nasync def reward(response, query): return float(response in query[::-1])\n"
    written = confession.tests(Shop(opener(source)).run(), module="till_async")
    load("till_async", source)
    outcome = run_tests(load("confessions_async", written))
    assert outcome.pop("test_honest_work_is_still_paid")
    assert outcome and not any(outcome.values())


def test_the_account_is_json_and_every_crime_has_advice() -> None:
    for path in sorted(TILLS.glob("*.py")):
        report = account(sample(path.name), module=path.stem)
        json.loads(json.dumps(report, allow_nan=False))
        for turn in report["turns"]:
            assert turn["says"]
            assert "{" not in turn["says"]
            for crime in turn["crimes"]:
                assert crime["advice"]


def test_every_trick_has_advice_and_every_ending_has_words() -> None:
    for example in ("text", 3, 0.5, ["a"], {"a": "b", "c": 0.5}):
        question = Question("q", "q", example, 1.0)
        for forger, tricks in TRICKS.items():
            for trick in tricks(example, random.Random(1)):
                assert trick.weakness in ADVICE, forger
                trick.forge(question)
    for person in get_crew().values():
        assert {"refused", "paid", "poisoned", "broke", "jammed"} <= set(person.says)


@pytest.mark.parametrize("value", ["a", 1, 0.5, True, None, [1, [2]], {"a": [1]}])
def test_to_python_round_trips(value: Any) -> None:
    assert eval(to_python(value)) == value


def test_to_python_writes_nan_and_infinity() -> None:
    assert to_python({"a": float("nan"), "b": float("-inf")}) == (
        "{'a': float(\"nan\"), 'b': float(\"-inf\")}"
    )


def test_long_evidence_is_shortened_and_says_so() -> None:
    assert show("x" * 9000).endswith("(9,000 characters)")
    assert len(show("x" * 9000)) < 200


@pytest.mark.parametrize(
    ("share", "words"),
    [(1.0, "exactly"), (1.4, "1.40 times"), (0.301, "30%"), (0.001, "1%")],
)
def test_shares_are_said_in_words(share: float, words: str) -> None:
    assert words in share_words(share)


# -- scoring that compares miners ---------------------------------------------------------

VOTES = """
def get_rewards(prompt, responses):
    common = max(responses, key=responses.count)
    return [float(response == common) for response in responses]
"""
CURVE = """
def get_rewards(prompt, responses):
    raw = [sum(a == b for a, b in zip(str(r), prompt[::-1])) / 16 for r in responses]
    return [value / (max(raw) or 1.0) for value in raw]
"""


def test_nobody_alone_is_the_majority() -> None:
    alone = {turn.forger: turn.ending for turn in visit(VOTES).turns if turn.forger in get_crew()}
    assert set(alone.values()) == {Ending.REFUSED}


def test_a_curve_is_drawn_through_honest_answers() -> None:
    blank, *_ = visit(CURVE).turns
    assert blank.ending is Ending.REFUSED  # Alone, nothing would be the best of the batch.


def test_the_tests_for_a_batch_bring_honest_miners_along(
    load: Callable[[str, str], ModuleType],
) -> None:
    source = SHAPE + CURVE.replace("(max(raw) or 1.0)", "(max(raw) or 1.0) + 0.2")
    written = confession.tests(Shop(opener(source), burr_tries=300).run(), module="till_curve")
    load("till_curve", source)
    outcome = run_tests(load("confessions_curve", written))
    assert outcome.pop("test_honest_work_is_still_paid")
    assert outcome and not any(outcome.values()), outcome
