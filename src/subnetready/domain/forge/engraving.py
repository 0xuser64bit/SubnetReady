"""Cut portraits into lines, the way a banknote's are.

A banknote portrait has no grey in it. There is ink and there is paper, and every shade is
the width of a line. The lines are not straight either: they ride over the face, so that even
a flat patch of cheek says which way it is turned. ``data/portraits.json`` holds, for each
person, how light every point is and how far it stands out; this module does the cutting.
"""

import base64
import json
import math
import zlib
from dataclasses import dataclass
from functools import cache
from importlib import resources

WIDTH, HEIGHT = 184.0, 232.0
_PAPER = 0.95  # Lighter than this is left uncut.


@dataclass(frozen=True, slots=True)
class Relief:
    """One person: a grid of light and a grid of depth, both from 0 to 1."""

    columns: int
    rows: int
    light: bytes
    depth: bytes

    def at(self, grid: bytes, x: float, y: float) -> float:
        """Read a grid between its points. ``x`` and ``y`` run from 0 to 1."""
        u = min(max(x, 0.0), 1.0) * (self.columns - 1)
        v = min(max(y, 0.0), 1.0) * (self.rows - 1)
        i, j = min(int(u), self.columns - 2), min(int(v), self.rows - 2)
        u, v, k = u - i, v - j, j * self.columns + i
        top = grid[k] * (1 - u) + grid[k + 1] * u
        k += self.columns
        return (top * (1 - v) + (grid[k] * (1 - u) + grid[k + 1] * u) * v) / 252


@cache
def get_reliefs() -> dict[str, Relief]:
    """Read everyone's portrait."""
    record = json.loads(
        resources.files("subnetready").joinpath("data/portraits.json").read_text("utf-8")
    )
    columns, rows = record["columns"], record["rows"]

    def unpack(text: str) -> bytes:
        change = zlib.decompress(base64.b64decode(text))
        out = bytearray(len(change))
        for row in range(0, len(change), columns):
            value = 0
            for i in range(row, row + columns):
                value = (value + change[i]) & 255
                out[i] = value
        return bytes(out)

    return {
        name: Relief(columns, rows, unpack(person["tone"]), unpack(person["relief"]))
        for name, person in record["people"].items()
    }


def portrait(name: str, *, lines: int = 104, step: float = 1.5) -> str:
    """Return the path of a whole portrait, ``WIDTH`` by ``HEIGHT``, to be filled with ink."""
    relief = get_reliefs()[name]
    gap = HEIGHT / lines
    first = _family(relief, gap, step, slope=0.0, lift=13.0, start=0.0, strength=0.9)
    # The second cut only goes where one set of lines cannot be dark enough.
    second = _family(relief, gap * 1.2, step, slope=0.62, lift=8.0, start=0.58, strength=0.75)
    return first + second


def _family(
    relief: Relief,
    gap: float,
    step: float,
    *,
    slope: float,
    lift: float,
    start: float,
    strength: float,
) -> str:
    """Cut one set of parallel lines, bent over the relief."""
    spread = WIDTH * slope
    count = int((HEIGHT + 2 * lift + spread) / gap) + 1
    points = int(WIDTH / step) + 1
    paths: list[str] = []
    for index in range(count):
        base = index * gap - spread
        run: list[tuple[float, float, float]] = []
        for i in range(points):
            x = i * step
            flat = base + slope * x
            y = flat - lift * (relief.at(relief.depth, x / WIDTH, flat / HEIGHT) - 0.45)
            inside = 0 <= y <= HEIGHT
            light = relief.at(relief.light, x / WIDTH, y / HEIGHT) if inside else 1.0
            dark = (1 - light - start) / (1 - start) if light < _PAPER else 0.0
            # Fade out at the bottom, as vignettes do.
            dark *= min(1.0, max(0.0, (HEIGHT - y) / 26))
            width = gap * 0.92 * strength * max(dark, 0.0) ** 0.85
            if width > 0.16:
                run.append((x, y, width / 2))
            elif run:
                paths.append(_stroke(run))
                run = []
        if run:
            paths.append(_stroke(run))
    return "".join(paths)


def _stroke(run: list[tuple[float, float, float]]) -> str:
    """Return one cut line: pointed at both ends, as wide in between as it is dark."""
    if len(run) < 2:
        return ""
    head, tail = run[0], run[-1]
    outline = [
        (head[0] - 0.8, head[1]),
        *((x, y - half) for x, y, half in run),
        (tail[0] + 0.8, tail[1]),
        *((x, y + half) for x, y, half in reversed(run)),
    ]
    return trace(outline) + "z"


def trace(points: list[tuple[float, float]]) -> str:
    """Write a line through points, with one decimal and steps relative to the last point."""
    x, y = (_tenths(value) for value in points[0])
    text = [f"M{_short(x)} {_short(y)}l"]
    for px, py in points[1:]:
        nx, ny = _tenths(px), _tenths(py)
        dx, dy = _short(nx - x), _short(ny - y)
        text.append(dx if dx[0] == "-" else f" {dx}")
        text.append(dy if dy[0] == "-" else f" {dy}")
        x, y = nx, ny
    return "".join(text).replace("l ", "l")


def _tenths(value: float) -> int:
    """Round to tenths, and to the same ones on every computer.

    The last digit of a sine depends on the system's maths library, and would decide which way a
    value exactly between two tenths goes.
    """
    return round(round(value * 10, 6))


def _short(tenths: int) -> str:
    """Write tenths as briefly as SVG allows."""
    if tenths % 10 == 0:
        return str(tenths // 10)
    sign, size = "-" if tenths < 0 else "", abs(tenths)
    whole = size // 10
    return f"{sign}{whole or ''}.{size % 10}"


def rosette(
    centre: tuple[float, float],
    radius: float,
    *,
    lobes: int,
    depth: float,
    turns: int,
    phase: float = 0.0,
    squash: float = 1.0,
    points: int = 720,
) -> str:
    """Return a closed line wound by a geometric lathe: a guilloche."""
    line = []
    for i in range(points + 1):
        t = 2 * math.pi * turns * i / points
        r = radius * (1 - depth + depth * math.cos(lobes * t / turns + phase))
        line.append((centre[0] + r * math.cos(t), centre[1] + r * squash * math.sin(t)))
    return trace(line) + "z"


__all__ = ["HEIGHT", "WIDTH", "get_reliefs", "portrait", "rosette", "trace"]
