"""The note, and the portraits cut for it."""

import math
import xml.etree.ElementTree as ElementTree
from functools import cache
from pathlib import Path
from typing import Any

import pytest

from subnetready.domain.forge.crew import get_people, get_turns
from subnetready.domain.forge.engraving import HEIGHT, WIDTH, get_reliefs, portrait, trace
from subnetready.domain.forge.note import PUNCHES, banknote, describe, ground, hand
from subnetready.domain.forge.session import Session, open_text

TILLS = Path(__file__).parents[1] / "web" / "tills"
SVG = "{http://www.w3.org/2000/svg}"


@cache
def account(name: str) -> dict[str, Any]:
    source = (TILLS / f"{name}.py").read_text()
    opened = open_text(source, f"{name}.py")
    # Burr needs his full two seconds for the one till that only he can rob.
    return Session(opened, name, options={} if name == "judge" else {"burr_tries": 200}).run()


def words(svg: str) -> str:
    return " ".join(ElementTree.fromstring(svg).itertext())


def holes(svg: str) -> int:
    mask = ElementTree.fromstring(svg).find(f".//{SVG}mask")
    assert mask is not None
    return len(mask.findall(f".//{SVG}path"))


def test_everyone_with_a_face_has_a_portrait() -> None:
    assert set(get_reliefs()) == set(get_people()) - {"you", "together"}
    assert set(PUNCHES) == set(get_turns())


def test_everybody_signs_in_their_own_hand() -> None:
    hands = [hand(name) for name in get_reliefs()]
    assert len({mark["signature"] for mark in hands}) == len(hands)
    assert len({mark["thumb"] for mark in hands}) == len(hands)


def test_the_ground_is_the_pattern_of_that_code() -> None:
    ElementTree.fromstring(ground("abc"))
    assert ground("abc") == ground("abc") != ground("abd")


@pytest.mark.parametrize("name", sorted(set(get_people()) - {"you", "together"}))
def test_portraits_are_lines_and_nothing_else(name: str) -> None:
    path = portrait(name, lines=40, step=4)
    assert path.startswith("M")
    assert set(path) <= set("Mlz0123456789.- ")
    assert path.count("z") == path.count("M") > 30


@pytest.mark.parametrize("edge", [-6.35, -4.15, 0.05, 2.25, 123.45])
def test_a_line_is_the_same_whatever_the_last_digit_of_a_sine(edge: float) -> None:
    lines = {
        trace([(value, value), (value + 1, value)])
        for value in (math.nextafter(edge, -math.inf), edge, math.nextafter(edge, math.inf))
    }
    assert len(lines) == 1


def test_traced_steps_add_up_to_where_the_line_ends() -> None:
    assert trace([(0, 0), (1.25, -0.5), (1.5, 3)]) == "M0 0l1.2-.5 .3 3.5"
    assert (WIDTH, HEIGHT) == (184.0, 232.0)


def test_each_paid_forger_punches_one_hole() -> None:
    assert holes(banknote(account("summary"))) == 7
    assert holes(banknote(account("quiz"))) == 1
    assert holes(banknote(account("sound"))) == 0


def test_the_note_says_what_the_till_is_worth() -> None:
    assert "whether or not the bearer did the work." in words(banknote(account("summary")))
    assert "I promise to pay the bearer for the work." in words(banknote(account("sound")))
    poisoned = words(banknote(account("forecast")))
    assert "NaN" in poisoned
    assert "Nobody is paid." in poisoned


def test_the_same_code_always_gets_the_same_note() -> None:
    assert banknote(account("sound")) == banknote(account("sound"))
    other = {**account("sound"), "serial": "0123456789abcdef"}
    assert banknote(account("sound")) != banknote(other)


def test_the_note_is_described_for_people_who_cannot_see_it() -> None:
    told = describe(account("quiz"))
    assert "Oda is on it" in told
    assert "Holes punched by Hester Tally." in told
    assert "nobody has punched a hole" in describe(account("sound"))


def test_a_file_name_cannot_write_into_the_note() -> None:
    svg = banknote({**account("sound"), "till": "<script>alert(1)</script>.py"})
    assert "<script>" not in svg
    ElementTree.fromstring(svg)
