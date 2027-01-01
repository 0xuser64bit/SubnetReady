"""Print the banknote a scoring function deserves.

A subnet's scoring function is a mint: whatever it accepts becomes money. So the result of a
visit is a note. Its pattern comes from the code's own hash, its face value is how much of
what the till pays buys real work, and the face on it belongs to whoever was paid most. Each
forger who got paid punches a hole, and each has a punch of their own, as railway conductors
had, so that anyone can tell later who was there.
"""

import hashlib
import math
import random
from collections.abc import Mapping
from html import escape
from typing import Any

from subnetready.domain.forge.crew import TOGETHER, get_crew, get_people
from subnetready.domain.forge.engraving import portrait, rosette, trace

WIDTH, HEIGHT = 1000, 460
MICROPRINT = "SEVEN FORGERS FAILING IS NOT PROOF · THERE ARE MORE THAN SEVEN FORGERS · "
PAPER, INK, SERIAL = "#eef1e8", "#17233f", "#b3262e"
# Iris printing: the plate is inked with several colours at once, and they meet on the roller.
IRIS: tuple[tuple[str, str, str], ...] = (
    ("#1f8a7d", "#7a6bb5", "#c2497a"),
    ("#3c7d3a", "#1c8a94", "#5a6fc0"),
    ("#b0527f", "#c07a2c", "#4f8a3f"),
    ("#2f74b5", "#8a5aa8", "#c05a3c"),
    ("#8a7a1e", "#2f8a6a", "#2f6ab0"),
    ("#a8492f", "#a04f8f", "#3f7ab0"),
)
# Everybody's punch, drawn around 0,0 about 30 units wide.
PUNCHES: dict[str, str] = {
    "blank": "M-14 0a14 14 0 1 0 28 0a14 14 0 1 0 -28 0z",
    "pell": "M-15 -8h11v12l-6 7h-5zM4 -8h11v12l-6 7h-5z",
    "quick": "M4 -17l-16 19h10l-4 15l17 -20h-10z",
    "ampersand": "M-4 -15h8v11h11v8h-11v11h-8v-11h-11v-8h11z",
    "reams": "M-15 -13h30v6h-30zM-15 -3h30v6h-30zM-15 7h30v6h-30z",
    "hester": "M-15 -13h4v26h-4zM-7 -13h4v26h-4zM1 -13h4v26h-4zM9 -13h4v26h-4z",
    "burr": "M0 -17l12 17l-12 17l-12 -17z",
    TOGETHER: "M-7 -8a7 7 0 1 0 14 0a7 7 0 1 0 -14 0zM-16 8a7 7 0 1 0 14 0a7 7 0 1 0 -14 0z"
    "M2 8a7 7 0 1 0 14 0a7 7 0 1 0 -14 0z",
}


def plate(account: Mapping[str, Any], *, turns: int | None = None) -> dict[str, Any]:
    """Return the parts of a note that a visit changes, after the first ``turns`` turns."""
    seen = {**account, "turns": account["turns"][:turns]}
    if turns is not None and turns < len(account["turns"]):
        last = seen["turns"][-1] if seen["turns"] else {"face_value": 100, "on_the_money": "oda"}
        seen |= {"face_value": last["face_value"], "on_the_money": last["on_the_money"]}
    robbers = robbed_by(seen)
    poisoned = any(t["ending"] == "poisoned" and not t["allowed"] for t in seen["turns"])
    sitter = get_people()[seen["on_the_money"]]
    return {
        "value": "NaN" if poisoned else str(seen["face_value"]),
        "under": "Not a number. Nobody is paid." if poisoned else "of every 100 paid buy real work",
        "promise": _promise(seen, robbers, poisoned=poisoned),
        "sitter": sitter.id,
        "name": sitter.name,
        "office": "For the work" if sitter.id == "oda" else "For the counterfeiters",
        "signature": _signature(sitter.id),
        "latent": "VOID" if robbers or not seen["honest"]["pay"] else "WORK",
        "label": describe(seen),
        "holes": _punched(robbers, str(account["serial"])),
        "lamp": _under_the_lamp(seen, robbers, str(account["serial"])),
    }


def banknote(
    account: Mapping[str, Any], *, turns: int | None = None, portraits: str | None = None
) -> str:
    """Return the note for an account of a visit, as one SVG document.

    The web page passes ``portraits``, the address of the portrait files, because it already
    has them. A note that leaves the page carries its portrait with it.
    """
    digest = hashlib.sha256(str(account["serial"]).encode()).digest()
    dice = random.Random(digest)
    left, middle, right = IRIS[digest[0] % len(IRIS)]
    print_ = plate(account, turns=turns)
    value, (first, second) = print_["value"], print_["promise"]
    till = str(account["till"]).rpartition("/")[2]
    serial = f"SR {str(account['serial'])[:8].upper()}"
    who = print_["sitter"]
    face = (
        f'<path d="{portrait(who)}"/>'
        if portraits is None
        else f'<use href="{portraits}{who}.svg#p"/>'
    )
    holes = "".join(f'<path d="{h["d"]}" transform="{h["at"]}"/>' for h in print_["holes"])
    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {WIDTH} {HEIGHT}" \
class="note" role="img" aria-label="{escape(print_["label"])}">
<style>.note .uv{{opacity:0}}.note:active .uv,.note.lit .uv{{opacity:1}}</style>
<defs>
<linearGradient id="iris" gradientUnits="userSpaceOnUse" x1="0" x2="{WIDTH}">\
<stop offset=".04" stop-color="{left}"/><stop offset=".48" stop-color="{middle}"/>\
<stop offset=".96" stop-color="{right}"/></linearGradient>
<pattern id="cut" width="6" height="3.1" patternUnits="userSpaceOnUse">\
<rect width="6" height="2.1" fill="{INK}"/></pattern>
<clipPath id="latent"><text class="latent" {_LATENT}>{print_["latent"]}</text></clipPath>
<mask id="holes"><rect width="{WIDTH}" height="{HEIGHT}" rx="5" fill="#fff"/>\
<g class="holes" fill="#000">{holes}</g></mask>
<path id="rim" d="M33 42.5H967V427H33V42.5"/>
</defs>
<g mask="url(#holes)">
<rect width="{WIDTH}" height="{HEIGHT}" fill="{PAPER}"/>
<g fill="none" stroke="url(#iris)">
<path d="{_waves(dice, 0.0)}" stroke-width=".9" opacity=".72"/>
<g clip-path="url(#latent)"><rect width="{WIDTH}" height="{HEIGHT}" fill="{PAPER}" stroke="none"/>\
<path d="{_waves(random.Random(digest), 3.0)}" stroke-width="1.15" opacity=".8"/></g>
{_rosettes(dice)}
</g>
<g fill="none" stroke="{INK}"><path d="{_border(dice)}" stroke-width=".75"/>\
<path d="M14 14H986V446H14zM36 36H964V424H36z" stroke-width="1.1"/></g>
<text font-size="3.1" letter-spacing=".25" font-family="Helvetica, Arial, sans-serif" \
fill="{INK}"><textPath href="#rim">{MICROPRINT * 14}</textPath></text>
<g class="portrait" fill="{INK}" transform="translate(672 52) scale(1.48)">{face}</g>
<g fill="{INK}" font-family="{_FACE}">
<text class="value" x="62" y="196" font-size="{112 if value in {"100", "NaN"} else 150}" \
font-weight="800" letter-spacing="-5" fill="url(#cut)" stroke="{INK}" stroke-width="2.2">\
{value}</text>
<text class="under" x="66" y="226" font-size="13.4" font-weight="700">{print_["under"]}</text>
<text x="490" y="84" font-size="15" text-anchor="middle" letter-spacing="2.5">THE TILL OF</text>
<text x="490" y="{_fit(till, 124)[1]:.0f}" font-size="{_fit(till, 124)[0]:.1f}" \
text-anchor="middle" font-weight="800">{escape(till)}</text>
<g class="promise" font-size="14.8" text-anchor="middle" font-style="italic">\
<text x="484" y="172">{escape(first)}</text><text x="484" y="195">{escape(second)}</text></g>
<text class="name" x="808" y="413" font-size="13.5" text-anchor="middle" font-style="italic">\
{escape(print_["name"])}</text>
<text class="office" x="490" y="404" font-size="11" text-anchor="middle">{print_["office"]}</text>
</g>
<path class="signature" d="{print_["signature"]}" fill="none" stroke="{INK}" \
stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round" transform="translate(402 346)"/>
<g fill="{SERIAL}" font-family="{_TYPED}" font-weight="700" font-size="19" \
letter-spacing="1.5"><text x="62" y="404">{serial}</text>\
<text transform="translate(662 300) rotate(-90)" font-size="14">{serial}</text></g>
<g class="uv">{print_["lamp"]}</g>
</g>
</svg>
"""


def hand(name: str) -> dict[str, str]:
    """Return how somebody signs, and the print of their thumb, as SVG paths."""
    return {"signature": _signature(name), "thumb": _thumb(name)}


def ground(serial: str) -> str:
    """Return the pattern of a note with nothing printed on it yet."""
    digest = hashlib.sha256(serial.encode()).digest()
    dice = random.Random(digest)
    left, middle, right = IRIS[digest[0] % len(IRIS)]
    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {WIDTH} {HEIGHT}" \
preserveAspectRatio="none"><linearGradient id="i" gradientUnits="userSpaceOnUse" x1="0" \
x2="{WIDTH}"><stop offset=".04" stop-color="{left}"/><stop offset=".48" stop-color="{middle}"/>\
<stop offset=".96" stop-color="{right}"/></linearGradient>\
<rect width="{WIDTH}" height="{HEIGHT}" fill="{PAPER}"/><g fill="none" stroke="url(#i)">\
<path d="{_waves(dice, 0.0)}" stroke-width=".9" opacity=".72"/>{_rosettes(dice)}</g>\
<path d="M14 14H986V446H14zM36 36H964V424H36z" fill="none" stroke="{INK}" \
stroke-width="1.1"/></svg>
"""


_FACE = "Besley, 'Clarendon Text', 'Bodoni 72', Georgia, serif"
_TYPED = "'Courier Prime', 'Courier New', monospace"
_LATENT = (
    'x="470" y="310" font-size="235" font-weight="900" text-anchor="middle" '
    'font-family="Helvetica, Arial, sans-serif" letter-spacing="6"'
)


def robbed_by(account: Mapping[str, Any]) -> list[str]:
    """Name everybody who got something out of this till that has to be fixed."""
    return [
        turn["forger"]
        for turn in account["turns"]
        if turn["forger"] in PUNCHES
        and not turn["allowed"]
        and turn["ending"] not in {"refused", "tipped"}
    ]


def describe(account: Mapping[str, Any]) -> str:
    """Say in words what the note shows, for people who cannot see it."""
    people = get_people()
    robbers = [people[name].name for name in robbed_by(account)]
    face = people[account["on_the_money"]].name
    if not robbers:
        return f"A banknote worth 100 of 100. {face} is on it, and nobody has punched a hole in it."
    worth = f"worth {account['face_value']} of 100"
    return f"A banknote {worth}. {face} is on it. Holes punched by {', '.join(robbers)}."


def _promise(account: Mapping[str, Any], robbers: list[str], *, poisoned: bool) -> tuple[str, str]:
    if poisoned:
        return ("I promise to pay the bearer", "an amount that cannot be written down.")
    if not account["honest"]["pay"]:
        return ("I promise to pay the bearer,", "unless the bearer did the work.")
    if robbers:
        return ("I promise to pay the bearer,", "whether or not the bearer did the work.")
    others = "asked." if len(account["turns"]) >= len(get_crew()) else "are waiting."
    return ("I promise to pay the bearer for the work.", f"Seven others {others}")


def _fit(text: str, y: float) -> tuple[float, float]:
    """Set the till's name as large as the middle of the note allows."""
    size = min(38.0, 330 / max(len(text), 1) / 0.62)
    return size, y - (38 - size) / 3


def _punched(robbers: list[str], serial: str) -> list[dict[str, str]]:
    """Place the holes along the middle of the note, clear of the face and the value."""
    dice = random.Random(f"{serial} holes")
    places = []
    for index, (name, shape) in enumerate(PUNCHES.items()):
        x, y = 84 + index * 87, 268 + dice.uniform(-9, 9) + 8 * (index % 2)
        if name == TOGETHER:
            x, y = 626, y + 66  # The row is full. They stand under it.
        at = f"translate({x:.0f} {y:.0f}) rotate({dice.uniform(-14, 14):.0f})"
        if name in robbers:
            places.append({"forger": name, "d": shape, "at": at})
    return places


def _waves(dice: random.Random, shift: float) -> str:
    """Fill the note with lines that crowd and thin out, which photocopiers cannot follow."""
    first, second = dice.uniform(0.006, 0.011), dice.uniform(0.012, 0.02)
    phase, lean = dice.uniform(0, 6), dice.uniform(-0.05, 0.05)
    lines = []
    for row in range(64):
        base = 38 + row * 6.05 + shift
        line = []
        for x in range(38, 963, 14):
            swell = 9 * math.sin(x * first + phase + row * 0.06)
            ripple = 4 * math.sin(x * second - row * 0.11) + lean * (x - 500)
            line.append((float(x), min(max(base + swell + ripple, 37), 423)))
        lines.append(trace(line))
    return "".join(lines)


def _rosettes(dice: random.Random) -> str:
    """Wind the three rosettes that only this code would get."""
    parts = []
    for x, y, size in ((160, 150, 92), (490, 250, 148), (812, 236, 176)):
        for ring in range(3):
            lobes = dice.choice((11, 13, 17, 19, 23, 29))
            line = rosette(
                (x, y),
                size * (1 - 0.24 * ring),
                lobes=lobes,
                depth=dice.uniform(0.12, 0.24),
                turns=dice.choice((5, 6, 7, 8)),
                phase=dice.uniform(0, 6),
                points=900,
            )
            parts.append(f'<path d="{line}" stroke-width=".85" opacity=".85"/>')
    return "".join(parts)


def _border(dice: random.Random) -> str:
    """Weave the border from three strands."""
    waves = dice.choice((18, 20, 22))
    strands = []
    for strand in range(4):
        phase = strand * math.pi / 2
        for start, end in (
            ((14, 25), (986, 25)),
            ((975, 14), (975, 446)),
            ((986, 435), (14, 435)),
            ((25, 446), (25, 14)),
        ):
            length = math.dist(start, end)
            steps = int(length / 4)
            dx, dy = (end[0] - start[0]) / length, (end[1] - start[1]) / length
            line = []
            for i in range(steps + 1):
                along = length * i / steps
                off = 9.5 * math.sin(along * 2 * math.pi / (waves * 2) + phase)
                line.append((start[0] + dx * along - dy * off, start[1] + dy * along + dx * off))
            strands.append(trace(line))
    return "".join(strands)


def _signature(name: str) -> str:
    """Sign as this person always signs."""
    hand = random.Random(f"{name} signs here")
    x, line = 0.0, [(0.0, 20.0)]
    letters = len(name) + 4
    tall = {hand.randrange(letters) for _ in range(2)} | {0}
    for letter in range(letters):
        height = hand.uniform(26, 40) if letter in tall else hand.uniform(6, 13)
        width = hand.uniform(11, 17)
        lean = hand.uniform(0.25, 0.5)
        for i in range(1, 15):
            t = i / 14
            up = math.sin(math.pi * t) * height
            line.append((x + width * (t + 0.34 * math.sin(2 * math.pi * t)) + up * lean, 20 - up))
        x += width
    for i in range(1, 16):  # And a flourish back under the name.
        t = i / 15
        line.append((x + 16 * math.sin(math.pi * t) - (x - 8) * t, 20 + 13 * math.sin(2.6 * t)))
    return trace(line)


def _under_the_lamp(account: Mapping[str, Any], robbers: list[str], serial: str) -> str:
    """Draw what only ultraviolet shows: fibres, and a print from everyone who was paid."""
    dice = random.Random(f"{serial} fibres")
    people = get_people()
    marks = []
    for _ in range(46):
        x, y, turn = dice.uniform(40, 950), dice.uniform(40, 420), dice.uniform(0, 6.3)
        bend = dice.uniform(-6, 6)
        dx, dy = 11 * math.cos(turn), 11 * math.sin(turn)
        marks.append(f"M{x:.0f} {y:.0f}q{dx - bend:.0f} {dy + bend:.0f} {2 * dx:.0f} {2 * dy:.0f}")
    fibres = f'<path d="{"".join(marks)}" fill="none" stroke="#7dfbff" stroke-width="1.3"/>'
    lines = {
        turn["forger"]: next((c["line"] for c in turn["crimes"] if c["line"]), 0)
        for turn in account["turns"]
    }
    prints = ['<path d="M0 0H1000V460H0z" fill="#170b3d" opacity=".9"/>']
    for index, name in enumerate(robbers):
        x, y = 130 + index % 4 * 245 + 120 * (index // 4), 118 + index // 4 * 205
        who = people[name].name
        where = f"line {lines[name]}" if lines.get(name) else "no line"
        prints.append(
            f'<g transform="translate({x} {y})"><path transform="rotate({dice.uniform(-35, 35):.0f}'
            f') scale(1.5)" d="{_thumb(name)}" fill="none" stroke="#c8ff5a" stroke-width="1.5"/>'
            f'<g text-anchor="middle" font-weight="700" fill="#c8ff5a" font-family="{_TYPED}">'
            f'<text y="76" font-size="19">{escape(who)}</text>'
            f'<text y="97" font-size="17">{where}</text></g></g>'
        )
    if not robbers:
        prints.append(
            f'<text x="490" y="262" text-anchor="middle" font-size="22" font-weight="700" '
            f'fill="#c8ff5a" font-family="{_TYPED}">No prints but the honest miner\'s.</text>'
        )
    return prints[0] + fibres + "".join(prints[1:])


def _thumb(name: str) -> str:
    """Draw a thumbprint. Nobody else has this one."""
    whorl = random.Random(f"{name}'s thumb")
    skew, twist, folds = whorl.uniform(-0.5, 0.5), whorl.uniform(0.5, 1.6), whorl.choice((2, 3))
    ridges = []
    for ridge in range(1, 9):
        size = ridge * 3.6
        gap = whorl.uniform(0, 6.3)
        line = []
        for i in range(31):
            t = gap + i / 30 * 5.9
            r = size * (1 + 0.09 * math.sin(folds * t + twist * ridge))
            line.append((r * 0.76 * math.cos(t) + skew * size * 0.2, r * 1.1 * math.sin(t)))
        ridges.append(trace(line))
    return "".join(ridges)


__all__ = ["PUNCHES", "banknote", "describe", "plate", "robbed_by"]
