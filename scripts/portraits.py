"""Sculpt the crew, light them, and record each portrait as a small relief.

Banknote portraits are engraved after a model or a photograph. There is no photograph of
people who do not exist, so each head is modelled here from simple solids (signed distance
functions), lit from the upper left, and stored as two small grids: how light each point is,
and how far it stands out. ``domain/forge/engraving.py`` cuts lines from those grids.

    uv run python scripts/portraits.py
"""

import base64
import json
import zlib
from collections.abc import Callable
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
from numpy.typing import NDArray

OUTPUT = Path(__file__).resolve().parents[1] / "src/subnetready/data/portraits.json"
COLUMNS, ROWS = 138, 174
LEFT, RIGHT, TOP, BOTTOM = -1.42, 1.42, 1.72, -1.86

Array = NDArray[np.float64]
Solid = tuple[Array, Array]  # Distance to the surface, and how light the material is.


# -- solids --------------------------------------------------------------------------------


def ellipsoid(p: Array, centre: tuple[float, ...], radii: tuple[float, ...]) -> Array:
    q = (p - np.array(centre)) / np.array(radii)
    length = np.linalg.norm(q, axis=-1)
    inner = np.linalg.norm(q / np.array(radii), axis=-1)
    return length * (length - 1.0) / np.maximum(inner, 1e-6)


def capsule(
    p: Array, a: tuple[float, ...], b: tuple[float, ...], r0: float, r1: float | None = None
) -> Array:
    start, along = np.array(a), np.array(b) - np.array(a)
    t = np.clip(((p - start) @ along) / (along @ along), 0, 1)
    radius = r0 + (r0 if r1 is None else r1) * t - r0 * t
    return np.linalg.norm(p - start - t[..., None] * along, axis=-1) - radius


def ring(p: Array, centre: tuple[float, ...], radius: float, tube: float) -> Array:
    q = p - np.array(centre)
    flat = np.hypot(q[..., 0], q[..., 1]) - radius
    return np.hypot(flat, q[..., 2]) - tube


def box(
    p: Array,
    centre: tuple[float, ...],
    half: tuple[float, ...],
    turn: float = 0,
    soft: float = 0.03,
) -> Array:
    q = p - np.array(centre)
    c, s = np.cos(turn), np.sin(turn)
    q = np.stack([c * q[..., 0] + s * q[..., 1], -s * q[..., 0] + c * q[..., 1], q[..., 2]], -1)
    d = np.abs(q) - np.array(half)
    outside = np.linalg.norm(np.maximum(d, 0), axis=-1)
    return outside + np.minimum(d.max(axis=-1), 0) - soft


def blend(a: Array, b: Array, k: float) -> Array:
    h = np.clip(0.5 + 0.5 * (b - a) / k, 0, 1)
    return b * (1 - h) + a * h - k * h * (1 - h)


def carve(a: Array, b: Array, k: float) -> Array:
    return -blend(-a, b, k)


def add(scene: Solid, distance: Array, light: Array | float) -> Solid:
    nearer = distance < scene[0]
    return np.where(nearer, distance, scene[0]), np.where(nearer, light, scene[1])


# -- a face --------------------------------------------------------------------------------


def face(
    p: Array,
    *,
    wide: float = 1.0,
    jaw: float = 1.0,
    long: float = 1.0,
    cheek: float = 0.24,
    hollow: float = 0.0,
    nose: float = 1.0,
    hook: float = 0.0,
    brow: float = 0.06,
    frown: float = 0.0,
    open_eyes: float = 0.55,
    look: tuple[float, float] = (0.0, 0.0),
    smile: float = 0.0,
    lips: float = 1.0,
    chin: float = 0.17,
    ears: float = 1.0,
    lines: float = 0.0,
) -> Solid:
    """Return a head and neck. Every argument is a feature somebody might have."""
    mirrored = p.copy()
    mirrored[..., 0] = np.abs(mirrored[..., 0])
    m = mirrored
    d = ellipsoid(p, (0, 0.3, -0.05), (0.79 * wide, 0.93, 0.9))
    d = blend(d, ellipsoid(p, (0, -0.36 * long, 0.1), (0.56 * jaw, 0.6 * long, 0.66)), 0.28)
    d = blend(d, ellipsoid(m, (0.4 * wide, -0.16, 0.48), (cheek, cheek * 0.9, cheek)), 0.2)
    if hollow:
        d = carve(d, ellipsoid(m, (0.52 * wide, -0.48, 0.62), (0.2, 0.3, 0.3 * hollow)), 0.16)
    d = blend(d, ellipsoid(p, (0, -0.84 * long, 0.5), (chin * 1.25, chin, chin)), 0.16)
    d = carve(d, ellipsoid(m, (0.3, 0.13, 0.9), (0.2, 0.14, 0.17)), 0.13)
    d = blend(d, capsule(m, (0.13, 0.31 - frown, 0.83), (0.5, 0.31 + frown * 0.4, 0.66), brow), 0.1)
    bridge = capsule(p, (0, 0.24, 0.8), (0, -0.16, 0.99 + 0.1 * nose), 0.065, 0.1 * nose)
    d = blend(d, bridge, 0.09)
    if hook:
        d = blend(d, ellipsoid(p, (0, 0.02, 0.95), (0.06, 0.12, 0.1 + hook)), 0.08)
    d = blend(d, ellipsoid(m, (0.1 * nose, -0.2, 0.9), (0.075 * nose, 0.06, 0.09)), 0.05)
    d = carve(d, ellipsoid(m, (0.055 * nose, -0.275, 0.98), (0.032, 0.03, 0.06)), 0.02)
    curve = m[..., 0] ** 2 * smile
    mouth = p.copy()
    mouth[..., 1] = p[..., 1] - curve + 0.5 * long
    upper = ellipsoid(mouth, (0, 0.035, 0.76), (0.25, 0.045 * lips, 0.13))
    lower = ellipsoid(mouth, (0, -0.055, 0.755), (0.2, 0.058 * lips, 0.14))
    d = blend(blend(d, upper, 0.05), lower, 0.05)
    d = carve(d, ellipsoid(mouth, (0, -0.005, 0.9), (0.24, 0.012, 0.12)), 0.03)
    if lines:
        fold = capsule(m, (0.17, -0.16, 0.9), (0.36, -0.5, 0.68), 0.03 * lines)
        d = carve(d, fold, 0.07)
        for height in (0.55, 0.68, 0.8):
            wave = p.copy()
            wave[..., 1] -= height + 0.02 * np.cos(p[..., 0] * 7)
            d = carve(d, ellipsoid(wave, (0, 0, 0.86), (0.42, 0.014, 0.14 * lines)), 0.04)
    light = np.full(d.shape, 0.97)
    scene: Solid = (d, light)
    if ears:
        ear = ellipsoid(m, (0.83 * wide, 0.02, -0.08), (0.09 * ears, 0.25 * ears, 0.17 * ears))
        ear = carve(ear, ellipsoid(m, (0.92 * wide, 0.03, 0.03), (0.06, 0.15 * ears, 0.1)), 0.04)
        scene = (blend(scene[0], ear, 0.05), light)
    ball = ellipsoid(m, (0.3, 0.13, 0.64), (0.155, 0.145, 0.15))
    spot = np.hypot(p[..., 0] - np.sign(p[..., 0]) * 0.3 - look[0], p[..., 1] - 0.13 - look[1])
    eye = np.where(spot < 0.032, 0.0, np.where(spot < 0.068, 0.22, 1.0))
    eye = np.where(np.hypot(spot * 0 + p[..., 0] - np.sign(p[..., 0]) * 0.3 - look[0] + 0.03,
                            p[..., 1] - 0.13 - look[1] - 0.03) < 0.017, 1.0, eye)  # fmt: skip
    scene = add(scene, ball, eye)
    lid = ellipsoid(m, (0.3, 0.13, 0.64), (0.18, 0.168, 0.172))
    top = m[..., 1] - 0.13 - 0.15 * (2 * open_eyes - 1) + 0.25 * (m[..., 0] - 0.3) ** 2
    bottom = -(m[..., 1] - 0.13) - 0.075 - 0.05 * open_eyes
    scene = add(scene, np.maximum(lid, -top), 0.86)
    scene = add(scene, np.maximum(lid, -bottom), 0.93)
    neck = capsule(p, (0, -0.7, -0.15), (0, -1.7, -0.25), 0.36 * jaw)
    return blend(scene[0], neck, 0.1), scene[1]


def eyebrows(
    scene: Solid, p: Array, *, thick: float, tilt: float = 0.0, light: float = 0.2
) -> Solid:
    m = p.copy()
    m[..., 0] = np.abs(m[..., 0])
    brow = capsule(m, (0.13, 0.36 - tilt, 0.9), (0.49, 0.38 + tilt * 0.3, 0.71), thick, thick * 0.6)
    return add(scene, brow, light)


def shoulders(scene: Solid, p: Array, *, wide: float = 1.0, light: float = 0.35) -> Solid:
    body = ellipsoid(p, (0, -2.15, -0.25), (1.5 * wide, 0.75, 0.66))
    return add(scene, body, light)


def strands(p: Array, count: float, phase: float = 0.0) -> Array:
    """Make hair light and dark in bands that follow the head."""
    angle = np.arctan2(p[..., 0], p[..., 1] + 0.3)
    return 0.34 + 0.24 * np.sin(angle * count + phase + 1.2 * np.sin(p[..., 1] * 5))


def scalp(p: Array, *, over: float, line: float, back: float = -0.1) -> Array:
    """A cap of hair: the head again, a little larger, above a hairline."""
    hair = ellipsoid(p, (0, 0.33, back), (0.84 + over, 0.98 + over, 0.94 + over))
    edge = line + 0.55 * np.abs(p[..., 0]) ** 2.2 * -1.0
    return np.maximum(hair, -(p[..., 1] - edge) * 0.8 - np.maximum(-p[..., 2], 0) * 1.5)


# -- the crew ------------------------------------------------------------------------------


def blank(p: Array) -> Solid:
    """Mrs. Blank: pale, composed, eyes closed, a veil pinned to a small hat."""
    s = face(p, wide=0.95, jaw=0.9, long=1.04, cheek=0.2, nose=0.85, open_eyes=0.03, smile=0.16,
             lips=0.85, ears=0, chin=0.14, brow=0.035)  # fmt: skip
    s = eyebrows(s, p, thick=0.018, tilt=-0.05, light=0.5)
    hair = scalp(p, over=0.05, line=0.78)
    s = add(s, hair, 0.78 + 0.13 * np.sin(p[..., 0] * 46))
    m = p.copy()
    m[..., 0] = np.abs(m[..., 0])
    lash = np.maximum(ring(m, (0.3, 0.16, 0.77), 0.16, 0.016), m[..., 1] - 0.09)
    s = add(s, lash, 0.1)
    s = add(
        s, ellipsoid(p, (0, 1.28, -0.28), (0.42, 0.3, 0.4)), 0.75 + 0.2 * np.sin(p[..., 1] * 40)
    )
    s = add(s, ellipsoid(p, (0.2, 1.12, 0.42), (0.56, 0.12, 0.42)), 0.16)
    s = add(s, ellipsoid(p, (0.34, 1.26, 0.42), (0.28, 0.17, 0.26)), 0.1)
    collar = np.abs(np.hypot(p[..., 0], p[..., 2] + 0.17) - 0.4 - 0.04 * (p[..., 1] + 1.2)) - 0.03
    s = add(s, np.maximum(collar, np.abs(p[..., 1] + 1.18) - 0.2), 0.95)
    s = shoulders(s, p, wide=0.86, light=0.2)
    return add(s, ellipsoid(p, (0, -1.3, 0.32), (0.11, 0.14, 0.06)), 1.0)


def pell(p: Array) -> Solid:
    """Pell: round glasses, large ears, hair parted with a ruler, mouth ready to agree."""
    s = face(p, wide=0.9, jaw=0.84, long=0.98, cheek=0.2, nose=0.95, open_eyes=0.95, smile=0.35,
             lips=0.8, ears=1.35, chin=0.13, brow=0.04)  # fmt: skip
    s = eyebrows(s, p, thick=0.026, tilt=-0.07)
    part = np.where(np.abs(p[..., 0] + 0.28) < 0.025, 1.0, strands(p, 34))
    s = add(s, scalp(p, over=0.02, line=0.84), part)
    for side in (-1, 1):
        s = add(s, ring(p, (side * 0.31, 0.12, 0.98), 0.245, 0.024), 0.08)
        s = add(s, capsule(p, (side * 0.55, 0.15, 0.96), (side * 0.84, 0.13, 0.0), 0.02), 0.08)
    s = add(s, capsule(p, (-0.08, 0.15, 1.02), (0.08, 0.15, 1.02), 0.022), 0.08)
    for side in (-1, 1):
        s = add(s, box(p, (side * 0.2, -1.2, 0.3), (0.2, 0.11, 0.03), side * 0.5), 0.98)
    s = add(s, box(p, (0, -1.36, 0.36), (0.07, 0.1, 0.05)), 0.1)
    s = add(s, capsule(p, (0, -1.45, 0.38), (0, -1.9, 0.5), 0.07, 0.13), 0.15)
    return shoulders(s, p, wide=0.8, light=0.4)


def quick(p: Array) -> Solid:
    """Ines Quick: flat cap, scarf, chin up, already looking at the door."""
    s = face(p, wide=0.9, jaw=0.86, long=0.97, cheek=0.23, nose=0.9, open_eyes=0.72,
             look=(0.055, 0.0), smile=0.28, lips=1.15, ears=0.9, chin=0.15, brow=0.045)  # fmt: skip
    s = eyebrows(s, p, thick=0.034, tilt=0.0)
    s = add(s, scalp(p, over=0.05, line=0.72), strands(p, 22, 1.0))
    wild = p.copy()
    wild[..., 0] += 0.09 * np.sin(p[..., 1] * 9)
    for x, y, r in ((-0.86, 0.1, 0.2), (-0.98, 0.34, 0.24), (-0.9, -0.16, 0.16), (0.84, 0.2, 0.16)):
        s = add(s, ellipsoid(wild, (x, y, -0.05), (r, r * 1.2, r)), strands(p, 30))
    s = add(s, ellipsoid(p, (-0.05, 1.02, 0.0), (1.02, 0.36, 0.98)), 0.5 + 0.13 * _tweed(p))
    s = add(s, ellipsoid(p, (0.08, 0.84, 0.72), (0.66, 0.09, 0.5)), 0.32)
    s = add(s, ellipsoid(p, (-0.05, 1.36, 0.0), (0.08, 0.05, 0.08)), 0.3)
    for y, r in ((-1.02, 0.5), (-1.2, 0.58)):
        loop = np.hypot(np.hypot(p[..., 0], p[..., 2] + 0.12) - r, (p[..., 1] - y) * 0.9) - 0.13
        s = add(s, loop, 0.62 + 0.3 * np.sign(np.sin(np.arctan2(p[..., 0], p[..., 2]) * 16)))
    fly = p.copy()
    fly[..., 1] -= 0.16 * np.sin(p[..., 0] * 4.6 + 0.6) - 0.1 * (p[..., 0] + 0.4)
    fly[..., 2] -= 0.1 * np.sin(p[..., 0] * 7)
    fringe = 0.04 * np.sign(np.sin(p[..., 1] * 60))
    tail = box(fly, (-0.86 + 0.02, -1.08, 0.3), (0.5, 0.15, 0.03))
    tail = np.maximum(tail, -(p[..., 0] + 1.36 + fringe))
    s = add(s, tail, 0.62 + 0.3 * np.sign(np.sin(p[..., 0] * 22)))
    return shoulders(s, p, wide=0.84, light=0.3)


def ampersand(p: Array) -> Solid:
    """Dr. Ampersand: bald, monocle, waxed moustache, beard to a point, disappointed in you."""
    s = face(p, wide=1.0, jaw=0.84, long=1.05, cheek=0.19, hollow=0.7, nose=1.1, hook=0.05,
             open_eyes=0.42, look=(0.0, -0.01), smile=-0.1, ears=1.05, lines=0.8,
             brow=0.07, frown=0.03)  # fmt: skip
    s = eyebrows(s, p, thick=0.042, tilt=0.05, light=0.25)
    sides = ellipsoid(np.abs(p) * [1, 0, 1] + p * [0, 1, 0], (0.8, 0.2, -0.3), (0.17, 0.42, 0.42))
    s = add(s, sides, strands(p, 30))
    m = p.copy()
    m[..., 0] = np.abs(m[..., 0])
    s = add(s, capsule(m, (0.03, -0.37, 0.98), (0.34, -0.43, 0.84), 0.075, 0.045), strands(p, 50))
    s = add(s, capsule(m, (0.34, -0.43, 0.84), (0.52, -0.24, 0.72), 0.045, 0.012), 0.2)
    beard = capsule(p, (0, -0.72, 0.72), (0, -1.24, 0.82), 0.17, 0.025)
    s = add(s, beard, 0.32 + 0.22 * np.sin(p[..., 0] * 60))
    s = add(s, ring(p, (0.31, 0.12, 0.97), 0.225, 0.026), 0.06)
    s = add(s, capsule(p, (0.52, 0.0, 0.94), (0.72, -1.3, 0.45), 0.012), 0.06)
    for side in (-1, 1):
        s = add(s, box(p, (side * 0.21, -1.36, 0.36), (0.19, 0.11, 0.05), side * 0.25), 0.1)
        s = add(s, box(p, (side * 0.34, -1.24, 0.2), (0.16, 0.16, 0.03), side * 0.8), 0.98)
    s = add(s, ellipsoid(p, (0, -1.36, 0.42), (0.07, 0.08, 0.07)), 0.1)
    return shoulders(s, p, wide=0.92, light=0.22)


def reams(p: Array) -> Solid:
    """Aunt Reams: more of everything, including hat, hair, necklace and opinion."""
    s = face(p, wide=1.13, jaw=1.3, long=0.95, cheek=0.33, nose=1.05, open_eyes=0.5, smile=0.5,
             lips=1.2, ears=0.8, chin=0.2, brow=0.05, lines=0.4)  # fmt: skip
    s = eyebrows(s, p, thick=0.028, tilt=-0.09, light=0.3)
    s = (blend(s[0], ellipsoid(p, (0, -0.9, 0.16), (0.62, 0.26, 0.5)), 0.13), s[1])
    curls = p.copy()
    for i in range(15):
        turn = np.pi * (i / 14 * 1.36 - 0.18)
        at = (1.06 * np.cos(turn), 0.34 + 0.86 * np.sin(turn), 0.06)
        s = add(s, ellipsoid(curls, at, (0.25, 0.25, 0.3)), 0.5 + 0.34 * _curl(p, at))
    s = add(s, ellipsoid(p, (0, 1.1, 0.12), (1.34, 0.1, 0.8)), 0.14)
    s = add(s, ellipsoid(p, (0, 1.34, 0.0), (0.66, 0.34, 0.6)), 0.2)
    for i in range(6):  # A hat trimmed with paper.
        sheet = box(
            p, (-0.3 + 0.03 * i, 1.24 + 0.055 * i, 0.58), (0.34, 0.015, 0.2), 0.1 * (i % 3 - 1)
        )
        s = add(s, sheet, 0.98 if i % 2 else 0.7)
    for i in range(13):
        turn = np.pi * (i / 12 * 0.9 + 1.05)
        at = (0.66 * np.cos(turn), -1.02 + 0.34 * np.sin(turn), 0.5 - 0.2 * np.cos(turn) ** 2)
        s = add(s, ellipsoid(p, at, (0.075, 0.075, 0.075)), 1.0)
    return shoulders(s, p, wide=1.1, light=0.34)


def hester(p: Array) -> Solid:
    """Hester Tally: thin, unblinking, hair pulled back hard, a pencil where you can see it."""
    s = face(p, wide=0.87, jaw=0.76, long=1.1, cheek=0.17, hollow=1.0, nose=0.95, hook=0.06,
             open_eyes=0.66, look=(-0.05, 0.0), smile=-0.06, lips=0.6, ears=1.0, chin=0.13,
             lines=1.0, brow=0.05, frown=0.025)  # fmt: skip
    s = eyebrows(s, p, thick=0.02, tilt=0.03, light=0.3)
    s = add(s, scalp(p, over=-0.02, line=0.8), 0.42 + 0.3 * np.sin(p[..., 0] * 44))
    s = add(
        s, ellipsoid(p, (0, 1.36, -0.3), (0.34, 0.27, 0.34)), 0.42 + 0.3 * np.sin(p[..., 1] * 44)
    )
    pencil = capsule(p, (0.66, 0.42, 0.42), (1.14, 0.02, -0.1), 0.045)
    s = add(s, pencil, np.where(p[..., 0] > 1.02, 0.3, 0.92))
    s = add(s, capsule(p, (0.66, 0.42, 0.42), (0.59, 0.48, 0.5), 0.04, 0.008), 0.1)
    for side in (-1, 1):
        s = add(s, ellipsoid(p, (side * 0.76, -0.34, 0.02), (0.05, 0.09, 0.05)), 0.15)
        s = add(s, box(p, (side * 0.17, -1.3, 0.24), (0.18, 0.13, 0.03), side * 0.75), 0.95)
    s = add(s, ellipsoid(p, (0, -1.42, 0.34), (0.06, 0.06, 0.04)), 0.2)
    return shoulders(s, p, wide=0.78, light=0.28)


def burr(p: Array) -> Solid:
    """Burr: an old engraver, a loupe pushed up on his forehead, beard full of copper dust."""
    s = face(p, wide=1.02, jaw=1.02, long=1.0, cheek=0.24, hollow=0.3, nose=1.25, open_eyes=0.38,
             look=(0.0, -0.03), ears=1.25, lines=1.2, brow=0.09, frown=0.035)  # fmt: skip
    s = eyebrows(s, p, thick=0.062, tilt=0.02, light=0.7)
    m = p.copy()
    m[..., 0] = np.abs(m[..., 0])
    hang = p.copy()
    hang[..., 0] += 0.05 * np.sin(p[..., 1] * 9)
    beard = ellipsoid(hang, (0, -0.72, 0.34), (0.72, 0.52, 0.56))
    for x, low, r in (
        (-0.34, -1.42, 0.16),
        (-0.1, -1.62, 0.2),
        (0.2, -1.55, 0.18),
        (0.42, -1.3, 0.14),
    ):
        lock = capsule(hang, (x * 0.9, -0.8, 0.52), (x, low, 0.56), 0.27, r * 0.3)
        beard = blend(beard, lock, 0.07)
    beard = carve(beard, ellipsoid(p, (0, -0.5, 1.0), (0.2, 0.06, 0.3)), 0.06)
    wave = 0.74 + 0.24 * np.sin(p[..., 0] * 34 + 2.6 * np.sin(p[..., 1] * 4.2))
    s = add(s, np.maximum(beard, p[..., 1] + 0.26 - 0.7 * np.abs(p[..., 0]) ** 1.6), wave)
    s = add(s, capsule(m, (0.04, -0.35, 1.02), (0.42, -0.52, 0.78), 0.1, 0.05), wave)
    tuft = ellipsoid(m, (0.84, 0.34, -0.1), (0.24, 0.36, 0.34))
    s = add(s, tuft, 0.7 + 0.26 * np.sin(p[..., 1] * 30 + p[..., 0] * 18))
    s = add(s, _band(p, 0.72, 0.035, 0.1), 0.18)
    barrel = capsule(p, (0.3, 0.72, 0.8), (0.33, 0.82, 1.1), 0.17, 0.21)
    s = add(s, barrel, 0.14)
    s = add(s, ellipsoid(p, (0.335, 0.835, 1.24), (0.15, 0.15, 0.1)), 0.9)
    apron = shoulders(s, p, wide=1.0, light=0.5)
    for side in (-1, 1):
        apron = add(
            apron, capsule(p, (side * 0.62, -1.36, 0.3), (side * 0.4, -1.95, 0.6), 0.09), 0.16
        )
    return apron


def oda(p: Array) -> Solid:
    """Oda: a miner's helmet with the lamp lit, a level look, soot on one cheek."""
    s = face(p, wide=0.98, jaw=0.98, long=0.98, cheek=0.25, nose=1.0, open_eyes=0.74,
             smile=0.1, lips=1.15, ears=1.0, chin=0.18, brow=0.055)  # fmt: skip
    soot = np.hypot((p[..., 0] - 0.42) * 1.0, (p[..., 1] + 0.22) * 1.8 + 0.3 * p[..., 0] - 0.1)
    s = (s[0], np.where((soot < 0.15) & (s[1] > 0.95), 0.55, s[1]))
    s = eyebrows(s, p, thick=0.036, tilt=-0.01)
    for side in (-1, 1):
        braid = p.copy()
        braid[..., 0] += 0.035 * np.sin(p[..., 1] * 16)
        s = add(s, capsule(braid, (side * 0.8, 0.2, 0.05), (side * 0.72, -1.5, 0.36), 0.16, 0.12),
                0.4 + 0.25 * np.sin(p[..., 1] * 32 + side * p[..., 0] * 24))  # fmt: skip
    dome = ellipsoid(p, (0, 0.62, 0.0), (0.98, 0.84, 1.02))
    s = add(s, np.maximum(dome, -(p[..., 1] - 0.56)), 0.62)
    s = add(s, ellipsoid(p, (0, 0.6, 0.16), (1.12, 0.085, 1.16)), 0.5)
    s = add(s, capsule(p, (0, 0.72, 0.92), (0, 1.44, 0.1), 0.07), 0.55)
    s = add(s, capsule(p, (0, 0.95, 0.9), (0, 0.97, 1.16), 0.2, 0.25), 0.2)
    s = add(s, ellipsoid(p, (0, 0.97, 1.3), (0.2, 0.2, 0.12)), 2.2)
    for side in (-1, 1):
        s = add(s, box(p, (side * 0.24, -1.24, 0.28), (0.2, 0.12, 0.04), side * 0.55), 0.6)
    return shoulders(s, p, wide=0.96, light=0.45)


def ten(p: Array) -> Solid:
    """Vernon Ten: retired. A clerk's eyeshade, half-moon glasses, a moustache gone to seed."""
    s = face(p, wide=0.95, jaw=0.9, long=1.06, cheek=0.2, hollow=0.75, nose=1.3, hook=0.03,
             open_eyes=0.78, look=(0.02, 0.03), smile=0.12, ears=1.5, chin=0.14, lines=1.3,
             brow=0.07, frown=-0.02)  # fmt: skip
    s = eyebrows(s, p, thick=0.055, tilt=-0.09, light=0.88)
    m = p.copy()
    m[..., 0] = np.abs(m[..., 0])
    wisp = p.copy()
    wisp[..., 0] += 0.06 * np.sin(p[..., 1] * 13)
    for x, y, r in ((0.9, 0.3, 0.19), (0.99, 0.12, 0.15), (0.94, 0.5, 0.15)):
        for side in (-1, 1):
            tuft = ellipsoid(wisp, (side * x, y, -0.16), (r, r * 1.15, r))
            s = add(s, tuft, 0.78 + 0.22 * np.sin(p[..., 1] * 34 + p[..., 0] * 20))
    hair = 0.72 + 0.26 * np.sin(p[..., 0] * 46 + 2.0 * np.sin(p[..., 1] * 6))
    s = add(s, capsule(m, (0.03, -0.34, 1.02), (0.3, -0.45, 0.88), 0.1, 0.085), hair)
    s = add(s, capsule(m, (0.3, -0.45, 0.88), (0.46, -0.78, 0.7), 0.085, 0.02), hair)
    for side in (-1, 1):  # Half-moons, low on the nose, so that he can look over them.
        rim = ring(p, (side * 0.29, -0.05, 1.02), 0.215, 0.03)
        s = add(s, np.maximum(rim, p[..., 1] + 0.05), 0.04)
        bar = capsule(p, (side * 0.07, -0.05, 1.07), (side * 0.51, -0.05, 0.98), 0.026)
        s = add(s, bar, 0.04)
        s = add(s, capsule(p, (side * 0.51, -0.05, 0.98), (side * 0.84, 0.1, 0.0), 0.02), 0.06)
    s = add(s, _band(p, 0.74, 0.04, 0.07), 0.16)
    tip = p.copy()
    tip[..., 1] -= 0.3 * np.maximum(p[..., 2] - 0.4, 0)  # Pushed up, so that he can read.
    peak = ellipsoid(tip, (0, 0.72, 0.5), (0.94, 0.05, 0.66))
    s = add(s, np.maximum(peak, -(p[..., 2] - 0.2)), 0.42 + 0.1 * np.sin(p[..., 0] * 8))
    for side in (-1, 1):
        s = add(s, box(p, (side * 0.3, -1.2, 0.16), (0.2, 0.15, 0.03), side * 0.7), 0.98)
        s = add(s, box(p, (side * 0.17, -1.34, 0.3), (0.12, 0.08, 0.03), side * 0.35 + 0.14), 0.2)
    s = add(s, ellipsoid(p, (0.02, -1.31, 0.32), (0.06, 0.07, 0.06)), 0.12)
    s = shoulders(s, p, wide=0.86, light=0.5)
    for i in range(7):  # A flower he forgot to take out of his buttonhole.
        turn = i / 7 * 2 * np.pi
        petal = (0.66 + 0.1 * np.cos(turn), -1.52 + 0.1 * np.sin(turn) - 0.02 * i, 0.42)
        s = add(s, ellipsoid(p, petal, (0.06, 0.06, 0.05)), 0.95)
    return add(s, ellipsoid(p, (0.66, -1.54, 0.47), (0.05, 0.05, 0.04)), 0.15)


def _tweed(p: Array) -> Array:
    return np.sign(
        np.sin(p[..., 0] * 30 + p[..., 1] * 30) * np.sin(p[..., 0] * 30 - p[..., 1] * 30)
    )


def _curl(p: Array, at: tuple[float, ...]) -> Array:
    dx, dy = p[..., 0] - at[0], p[..., 1] - at[1]
    return np.sin(np.hypot(dx, dy) * 42 + np.arctan2(dy, dx))


def _band(p: Array, height: float, thick: float, half: float) -> Array:
    shell = np.abs(ellipsoid(p, (0, 0.33, -0.05), (0.85, 0.98, 0.95))) - thick
    return np.maximum(shell, np.abs(p[..., 1] - height) - half)


CREW: dict[str, Callable[[Array], Solid]] = {
    "blank": blank, "pell": pell, "quick": quick, "ampersand": ampersand,
    "reams": reams, "hester": hester, "burr": burr, "oda": oda,
    "ten": ten,
}  # fmt: skip
TURNS = {"blank": 0.16, "pell": 0.0, "quick": 0.42, "ampersand": -0.34, "reams": 0.12,
         "hester": -0.42, "burr": 0.26, "oda": 0.2, "ten": -0.24}  # fmt: skip
TILTS = {"quick": -0.07, "pell": 0.06, "blank": 0.04, "burr": 0.03, "ten": -0.05}


# -- light ---------------------------------------------------------------------------------


def sculpt(name: str) -> tuple[Array, Array, NDArray[np.bool_]]:
    """Return lightness, relief and coverage for one portrait."""
    solid, turn, tilt = CREW[name], TURNS[name], TILTS.get(name, 0.0)
    xs = np.linspace(LEFT, RIGHT, COLUMNS)
    ys = np.linspace(TOP, BOTTOM, ROWS)
    x, y = np.meshgrid(xs, ys)
    c, s, ct, st = np.cos(turn), np.sin(turn), np.cos(tilt), np.sin(tilt)

    def scene(p: Array) -> Solid:
        # Turn the head, and the shoulders half as much.
        a = np.stack(
            [ct * p[..., 0] + st * p[..., 1], -st * p[..., 0] + ct * p[..., 1], p[..., 2]], -1
        )
        q = np.stack([c * a[..., 0] - s * a[..., 2], a[..., 1], s * a[..., 0] + c * a[..., 2]], -1)
        return solid(q)

    depth = np.full(x.shape, 2.2)
    for _ in range(90):
        distance, _ = scene(np.stack([x, y, depth], -1))
        depth = np.maximum(depth - np.clip(distance, -0.05, 0.3) * 0.75, -1.6)
    at = np.stack([x, y, depth], -1)
    distance, light = scene(at)
    hit = (distance < 0.03) & (depth > -1.55)
    step = 0.012
    normal = np.stack(
        [scene(at + step * axis)[0] - scene(at - step * axis)[0] for axis in np.eye(3)],
        -1,
    )
    normal /= np.maximum(np.linalg.norm(normal, axis=-1, keepdims=True), 1e-9)
    key = np.array([-0.56, 0.58, 0.6])
    key /= np.linalg.norm(key)
    shade = np.ones(x.shape)
    reach = np.full(x.shape, 0.06)
    for _ in range(26):
        near, _ = scene(at + normal * 0.03 + key * reach[..., None])
        shade = np.minimum(shade, np.clip(7 * near / reach, 0, 1))
        reach = reach + np.clip(near, 0.03, 0.2)
    hollow = np.zeros(x.shape)
    for radius in (0.05, 0.12, 0.25):
        hollow += np.clip(radius - scene(at + normal * radius)[0], 0, None) / radius / 3
    diffuse = np.clip(normal @ key, 0, 1) * (0.25 + 0.75 * shade)
    fill = np.clip(normal @ np.array([0.75, 0.05, 0.55]), 0, 1)
    edge = np.clip(normal[..., 2], 0, 1)
    tone = (0.13 + 0.86 * diffuse + 0.2 * fill) * (1 - 0.72 * hollow) * (0.5 + 0.5 * edge**0.5)
    tone = np.clip(tone / np.percentile(tone[hit], 97), 0, 1) ** 0.62 * light
    # Bring out the features: a face is recognised by its edges, and lines blur edges.
    weight = hit.astype(float)
    around = soften(tone * weight, 5) / np.maximum(soften(weight, 5), 1e-3)
    tone = np.clip(tone + 1.1 * (tone - around), 0, 1)
    # The back of the relief is brought up to the person, so that no line falls off an edge.
    ground = np.where(hit, depth, -0.6)
    return tone, soften(ground, 2), hit


def soften(values: Array, radius: int) -> Array:
    """Blur a grid with two passes of a box."""
    for _ in range(2):
        for axis in (0, 1):
            pad = [(radius, radius) if a == axis else (0, 0) for a in (0, 1)]
            wide = np.pad(values, pad, mode="edge")
            values = np.stack([np.roll(wide, s, axis) for s in range(-radius, radius + 1)]).mean(0)
            keep = [slice(radius, -radius) if a == axis else slice(None) for a in (0, 1)]
            values = values[tuple(keep)]
    return values


def pack(values: Array) -> str:
    # 64 steps of grey are more than a line's width can show.
    data = (np.clip(np.round(values * 63), 0, 63) * 4).astype(np.uint8)
    change = np.diff(data, axis=1, prepend=0).astype(np.uint8)  # Neighbours are alike.
    return base64.b64encode(zlib.compress(change.tobytes(), 9)).decode()


def main() -> None:
    """Sculpt everyone and write the reliefs."""
    people = {}
    with ProcessPoolExecutor(max_workers=4) as workers:
        reliefs = list(workers.map(sculpt, CREW))
    for name, (tone, depth, hit) in zip(CREW, reliefs, strict=True):
        covered = np.where(hit, tone * 0.97, 1.0)  # Nobody there is the lightest of all.
        people[name] = {"tone": pack(covered), "relief": pack((depth + 1.6) / 3.0)}
    record = {"columns": COLUMNS, "rows": ROWS, "people": people}
    OUTPUT.write_text(json.dumps(record, indent=1) + "\n")
    print(f"wrote {OUTPUT.name}: {OUTPUT.stat().st_size:,} bytes")


if __name__ == "__main__":
    main()
