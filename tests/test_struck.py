"""The banknote, as a terminal shows it."""

import io
import re
from functools import cache
from pathlib import Path
from typing import Any

import pytest
from rich.console import Console

from subnetready.cli.commands.forge import _print_text
from subnetready.domain.forge.engraving import get_reliefs
from subnetready.domain.forge.session import Session, open_text
from subnetready.domain.forge.struck import COLUMNS, ROWS, strike

TILLS = Path(__file__).resolve().parents[1] / "web" / "tills"


@cache
def account(name: str) -> dict[str, Any]:
    till = open_text((TILLS / f"{name}.py").read_text(encoding="utf-8"), f"{name}.py")
    return Session(till, name, options={"burr_seconds": 0.2}).run()


def words(cells: list[Any]) -> str:
    return "\n".join("".join(cell.text for cell in row) for row in cells)


def test_a_robbed_note_has_holes_you_can_see_through() -> None:
    cells = strike(account("summary"))
    assert len(cells) == ROWS
    assert {len(row) for row in cells} == {COLUMNS}
    assert sum(cell.ground is None for row in cells for cell in row) > 40
    assert "The till of summary.py" in words(cells)
    assert "SR " in words(cells)


def test_a_sound_note_has_none() -> None:
    cells = strike(account("sound"))
    assert not any(cell.ground is None for row in cells for cell in row)
    assert "For the work: Oda" in words(cells)


def test_a_poisoned_note_says_so() -> None:
    assert "Not a number. Nobody is paid." in words(strike(account("forecast")))


@pytest.mark.parametrize("sitter", sorted(set(get_reliefs()) - {"ten"}))
def test_everybody_can_be_on_the_money(sitter: str) -> None:
    strike({**account("summary"), "on_the_money": sitter})


def test_a_long_name_stays_on_the_note() -> None:
    cells = strike({**account("summary"), "till": f"{'a_very_long_name_' * 6}.py"})
    assert {len(row) for row in cells} == {COLUMNS}
    assert "…" in words(cells)


def printed(*, width: int, terminal: bool) -> str:
    out = io.TextIOWrapper(io.BytesIO(), encoding="utf-8")
    console = Console(
        file=out,
        width=width,
        force_terminal=terminal,
        color_system="truecolor" if terminal else None,
        legacy_windows=False,
    )
    _print_text(account("summary"), console, None, None)
    out.seek(0)
    return out.read()


@pytest.mark.parametrize(
    ("width", "terminal", "struck"), [(120, True, True), (80, True, False), (120, False, False)]
)
def test_only_a_wide_terminal_gets_one(*, width: int, terminal: bool, struck: bool) -> None:
    assert ("▀" in printed(width=width, terminal=terminal)) is struck


@pytest.mark.parametrize("width", [60, 80, 100])
def test_a_terminal_never_breaks_a_word(width: int) -> None:
    text = re.sub(r"\x1b\[[\d;]*m", "", printed(width=width, terminal=True))
    assert max(map(len, text.splitlines())) <= width or width == 60  # Code is never rewrapped.
    fix = text.split("fix       ", 2)[1].split("\n\n")[0]
    assert " ".join(fix.split()) == (
        "Refuse empty answers before anything else. An empty text is inside every other text, "
        "and zero is less than every limit."
    )


def test_a_log_keeps_each_sentence_on_one_line() -> None:
    assert "An empty text is inside every other text, and zero" in printed(width=60, terminal=False)
