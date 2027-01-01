"""Strike the banknote in a terminal.

A character cell can show four dots in two colours, which is enough for a small picture: the
same pattern, portrait and holes as the printed note. A hole is a place that is not painted at
all, so whatever is behind the terminal shows through.
"""

import hashlib
import math
import random
from collections.abc import Mapping
from typing import Any, NamedTuple

from subnetready.domain.forge.crew import TOGETHER
from subnetready.domain.forge.engraving import get_reliefs
from subnetready.domain.forge.note import INK, IRIS, PAPER, SERIAL, plate

Colour = tuple[int, int, int]

COLUMNS, ROWS = 92, 23
_ACROSS, _DOWN = 2 * COLUMNS, 2 * ROWS  # In dots, each twice as tall as it is wide.
_FACE_LEFT, _FACE_WIDTH, _FACE_HEIGHT = 110, 68, 43
# Which of the four dots get the ink: upper left, upper right, lower left, lower right.
_QUARTERS = {
    "▀": (1, 1, 0, 0),
    "▌": (1, 0, 1, 0),
    "▘": (1, 0, 0, 0),
    "▝": (0, 1, 0, 0),
    "▖": (0, 0, 1, 0),
    "▗": (0, 0, 0, 1),
    "▚": (1, 0, 0, 1),
}
_DIGITS = {
    "0": "01110 11011 11011 11011 11011 11011 01110",
    "1": "00110 01110 00110 00110 00110 00110 01111",
    "2": "01110 11011 00011 00110 01100 11001 11111",
    "3": "11110 00011 00011 01110 00011 00011 11110",
    "4": "00111 01011 11011 11011 11111 00011 00011",
    "5": "11111 11000 11110 00011 00011 11011 01110",
    "6": "01110 11000 11110 11011 11011 11011 01110",
    "7": "11111 10011 00110 00110 01100 01100 01100",
    "8": "01110 11011 11011 01110 11011 11011 01110",
    "9": "01110 11011 11011 11011 01111 00011 01110",
    "N": "11001 11101 11101 11111 10111 10111 10011",
    "a": "00000 00000 11110 00011 01111 11011 01111",
}
# Everybody's punch again, as small as it can be and still be theirs.
_PUNCHES = {
    "blank": ("01110", "11111", "11111", "11111", "01110"),
    "pell": ("11011", "11011", "01001", "10010", "00000"),
    "quick": ("00011", "00110", "01111", "00110", "01100"),
    "ampersand": ("00100", "00100", "11111", "00100", "00100"),
    "reams": ("11111", "00000", "11111", "00000", "11111"),
    "hester": ("10101", "10101", "10101", "10101", "10101"),
    "burr": ("00100", "01110", "11111", "01110", "00100"),
    TOGETHER: ("00110", "00110", "00000", "11011", "11011"),
}


class Cell(NamedTuple):
    """One character and its two colours. ``None`` is the terminal's own background."""

    text: str
    ink: Colour | None
    ground: Colour | None


def strike(account: Mapping[str, Any]) -> list[list[Cell]]:
    """Return the note for a finished visit, as rows of cells."""
    print_ = plate(account)
    serial = str(account["serial"])
    dots = _ground(serial)
    _engrave(dots, print_["sitter"])
    _number(dots, print_["value"])
    for hole in print_["holes"]:
        _punch(dots, hole["forger"], serial)
    cells = [
        [_cell(dots[y][x : x + 2] + dots[y + 1][x : x + 2]) for x in range(0, _ACROSS, 2)]
        for y in range(0, _DOWN, 2)
    ]
    till = str(account["till"]).rpartition("/")[2]
    first, second = print_["promise"]
    _write(cells, 2, 4, f"The till of {_short(till, 34)}")
    _write(cells, 11, 4, print_["under"])
    _write(cells, 17, 4, first)
    _write(cells, 18, 4, second)
    _write(cells, 20, 4, f"SR {serial[:8].upper()}", SERIAL)
    _write(cells, 20, 18, f"{print_['office']}: {print_['name']}")
    return cells


def _rgb(text: str) -> Colour:
    return int(text[1:3], 16), int(text[3:5], 16), int(text[5:7], 16)


def _mix(one: Colour, other: Colour, share: float) -> Colour:
    share = min(max(share, 0.0), 1.0)
    red, green, blue = (round(a + (b - a) * share) for a, b in zip(one, other, strict=True))
    return red, green, blue


def _ground(serial: str) -> list[list[Colour | None]]:
    """Print the code's own pattern, in the colours its plate was inked with."""
    digest = hashlib.sha256(serial.encode()).digest()
    dice = random.Random(digest)
    left, middle, right = (_rgb(colour) for colour in IRIS[digest[0] % len(IRIS)])
    paper, ink = _rgb(PAPER), _rgb(INK)
    first, second, phase = dice.uniform(0.02, 0.05), dice.uniform(0.06, 0.1), dice.uniform(0, 6)
    dots: list[list[Colour | None]] = []
    for y in range(_DOWN):
        line: list[Colour | None] = []
        for x in range(_ACROSS):
            along = x / (_ACROSS - 1) * 2
            tint = _mix(left, middle, along) if along < 1 else _mix(middle, right, along - 1)
            bend = 3.1 * math.sin(x * first + phase) + 1.7 * math.sin(x * second - y * 0.09)
            lines = 0.5 + 0.5 * math.cos((y + bend) * math.pi / 1.5)
            colour = _mix(paper, tint, 0.34 * lines)
            edge = min(x // 2, (_ACROSS - 1 - x) // 2, y, _DOWN - 1 - y)
            line.append(_mix(paper, ink, 0.8) if edge == 1 else paper if edge == 0 else colour)
        dots.append(line)
    return dots


def _engrave(dots: list[list[Colour | None]], name: str) -> None:
    relief, ink = get_reliefs()[name], _rgb(INK)
    for y in range(_FACE_HEIGHT):
        for x in range(_FACE_WIDTH):
            at = ((x + 0.5) / _FACE_WIDTH, (y + 0.5) / _FACE_HEIGHT)
            dark = (1 - relief.at(relief.light, *at)) ** 0.9
            under = dots[y + 2][_FACE_LEFT + x]
            if dark > 0.04 and under is not None:
                # Every second line is cut lighter. That is all it takes to look engraved.
                cut = dark * (1.12 if y % 2 else 0.78)
                dots[y + 2][_FACE_LEFT + x] = _mix(under, ink, cut)


def _number(dots: list[list[Colour | None]], value: str) -> None:
    ink = _rgb(INK)
    for index, figure in enumerate(value):
        for row, bits in enumerate(_DIGITS[figure].split()):
            for column, bit in enumerate(bits):
                if bit == "0":
                    continue
                for y in (7 + row * 2, 8 + row * 2):
                    for x in range(4):
                        shade = _mix(ink, _rgb(PAPER), 0.0 if y % 2 else 0.22)
                        dots[y][8 + index * 24 + column * 4 + x] = shade


def _punch(dots: list[list[Colour | None]], forger: str, serial: str) -> None:
    dice = random.Random(f"{serial} {forger}")
    left, top = 4 + list(_PUNCHES).index(forger) * 7, 26 + dice.randrange(3)
    if forger == TOGETHER:
        left, top = 47, 35  # The row is full. They stand under it.
    for row, bits in enumerate(_PUNCHES[forger]):
        for column, bit in enumerate(bits):
            if bit == "1":
                dots[top + row][2 * (left + column)] = None
                dots[top + row][2 * (left + column) + 1] = None


def _cell(dots: list[Colour | None]) -> Cell:
    """Put four dots into one cell, in the two colours that come closest."""
    solid = [dot for dot in dots if dot is not None]
    if len(solid) < 4:  # Holes are cut in whole cells' width, so a half block is enough.
        above, below = dots[0], dots[2]
        if above is None:
            return Cell(" " if below is None else "▄", below, None)
        return Cell("▀", above, None)
    best: tuple[float, Cell] | None = None
    for text, pattern in _QUARTERS.items():
        groups = [
            [d for d, on in zip(solid, pattern, strict=True) if on == side] for side in (1, 0)
        ]
        ink, ground = (_average(group) for group in groups)
        error = sum(
            (a - b) ** 2
            for group, mean in zip(groups, (ink, ground), strict=True)
            for dot in group
            for a, b in zip(dot, mean, strict=True)
        )
        if best is None or error < best[0]:
            best = error, Cell(text, ink, ground)
    assert best is not None
    return best[1]


def _average(colours: list[Colour]) -> Colour:
    red, green, blue = (round(sum(part) / len(colours)) for part in zip(*colours, strict=True))
    return red, green, blue


def _write(cells: list[list[Cell]], row: int, left: int, text: str, colour: str = INK) -> None:
    for index, letter in enumerate(text):
        cells[row][left + index] = Cell(letter, _rgb(colour), _rgb(PAPER))


def _short(text: str, limit: int) -> str:
    return text if len(text) <= limit else f"{text[: limit - 1]}…"


__all__ = ["COLUMNS", "ROWS", "Cell", "strike"]
