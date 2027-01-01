"""What the web page can ask for, tested without a browser."""

import json
from pathlib import Path
from typing import Any

import pytest

from subnetready.domain.forge import booth
from subnetready.domain.forge.booth import Booth
from subnetready.domain.forge.crew import get_crew

TILLS = Path(__file__).parents[1] / "web" / "tills"


# No number written here is close to the answer, so Burr has to climb to it.
SLOW_TO_CRACK = """
import itertools
_count = itertools.count()

def new_challenge():
    return next(_count)

def solve(challenge):
    return 5000 ** 0.5

def score(challenge, answer):
    return max(0.0, 1 - abs(answer * answer - 5000) / 50)
"""


@pytest.fixture
def told(monkeypatch: pytest.MonkeyPatch) -> list[dict[str, Any]]:
    monkeypatch.setitem(booth.OPTIONS, "burr_tries", 200)
    return []


def window(told: list[dict[str, Any]]) -> Booth:
    return Booth(lambda text: told.append(json.loads(text)))


def sample(name: str) -> tuple[str, str]:
    return (TILLS / name).read_text(), name


def test_a_visit_is_told_as_it_happens(told: list[dict[str, Any]]) -> None:
    result = json.loads(window(told).visit(*sample("summary.py")))
    assert told[0]["type"] == "blank"
    assert 'href="/crew/oda.svg#p"' in told[0]["note"]
    turns = [event for event in told if event["type"] == "turn"]
    assert [event["forger"] for event in turns] == list(get_crew())
    values = [int(event["plate"]["value"]) for event in turns]
    assert values == sorted(values, reverse=True)
    assert values[-1] == result["account"]["face_value"] < 30
    assert len(turns[2]["plate"]["holes"]) == 3
    assert result["question"]


@pytest.mark.parametrize(
    ("source", "reason"),
    [
        ("def score(:", "does not parse: invalid syntax on line 1"),
        ("import numpy_is_not_here", "needs numpy_is_not_here, which this page does not have"),
        ("x = 1\ny = x / 0", "raised ZeroDivisionError: division by zero on line 2"),
        ("raise SystemExit(3)", "raised SystemExit: 3 on line 1"),
        ("x = 1", "no function named score"),
    ],
)
def test_a_file_that_cannot_be_used_says_why(
    told: list[dict[str, Any]], source: str, reason: str
) -> None:
    assert reason in json.loads(window(told).visit(source, "mine.py"))["failed"]


def test_burr_comes_back_when_he_is_paid(
    told: list[dict[str, Any]], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setitem(booth.OPTIONS, "burr_tries", 1)  # He has barely sat down.
    here = window(told)
    assert json.loads(here.engrave(0.01))["tries"] == 0
    here.visit(SLOW_TO_CRACK, "root.py")
    progress: dict[str, Any] = {"sold": False}
    for _ in range(20):
        progress = json.loads(here.engrave(0.25))
        if progress["sold"]:
            break
    assert progress["sold"]
    assert progress["account"]["turns"][-1]["ending"] == "paid"
    assert "burr" in [hole["forger"] for hole in progress["plate"]["holes"]]


def test_a_note_written_by_hand(told: list[dict[str, Any]]) -> None:
    here = window(told)
    assert "Let the crew in first" in json.loads(here.slip("x"))["failed"]
    here.visit(*sample("forecast.py"))
    result = json.loads(here.slip('{"price": 500, "confidence": NaN}'))
    assert result["ending"] == "poisoned"
    assert json.loads(here.slip("not even JSON"))["ending"] == "broke"


def test_the_note_that_is_kept_carries_its_portrait(told: list[dict[str, Any]]) -> None:
    here = window(told)
    assert json.loads(here.note()) == ""
    here.visit(*sample("sound.py"))
    svg = json.loads(here.note())
    assert "<use" not in svg
    assert "Seven others asked." in svg
