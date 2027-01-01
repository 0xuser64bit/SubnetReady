"""Bundle the engine for the web page.

The page runs the same Python as the command line, inside Pyodide. This script writes the
domain package, its data, the portraits and notes, and what the crew got away with at each
sample till, so the page has something true to show before Pyodide has loaded.

    uv run python scripts/build_web.py [--check]
"""

import argparse
import json
import random
import re
import secrets
from concurrent.futures import ProcessPoolExecutor
from dataclasses import asdict
from pathlib import Path
from typing import Any
from unittest.mock import patch

from subnetready.domain.catalog import get_rules
from subnetready.domain.forge.crew import TOGETHER, get_people
from subnetready.domain.forge.engraving import HEIGHT, WIDTH, portrait
from subnetready.domain.forge.note import PUNCHES, banknote, ground, hand, plate
from subnetready.domain.forge.session import Session, open_text
from subnetready.domain.mcp import check_source
from subnetready.domain.probe import CASES
from subnetready.domain.surface import get_surface

ROOT = Path(__file__).resolve().parents[1]
PACKAGE = ROOT / "src" / "subnetready"
PUBLIC = ROOT / "web" / "public"
TILLS = (
    ("summary", "Summaries", "It pays for summaries, and it looks reasonable."),
    ("forecast", "Forecasts", "It checks that every number is in range."),
    ("quiz", "Quiz", "It pays for right answers only."),
    ("judge", "Essays", "It marks them against a rubric miners never see."),
    ("votes", "Votes", "It pays miners for agreeing with each other."),
    ("sound", "Fixed", "The first one again, repaired after a visit from the crew."),
)
SAMPLES = (
    ("agent", "agent.py", "Plausible v11"),
    ("validator", "validator.py", "v10 validator"),
    ("auth", "miner_auth.py", "Unsafe btauth"),
    ("deploy", "deploy.sh", "Deploy script"),
    ("ready", "ready.py", "Clean v11"),
)


def engine() -> dict[str, str]:
    """Return the pure part of the package, as paths and texts."""
    paths = [
        PACKAGE / "__init__.py",
        *PACKAGE.glob("data/*.py"),
        *PACKAGE.glob("data/*.json"),
        *PACKAGE.glob("domain/**/*.py"),
    ]
    return {path.relative_to(ROOT / "src").as_posix(): path.read_text() for path in sorted(paths)}


def visit(identifier: str) -> dict[str, Any]:
    """Send the crew to one sample till, with dice that always fall the same way."""
    text = (ROOT / "web" / "tills" / f"{identifier}.py").read_text()
    dice = random.Random(identifier)
    random.seed(identifier)
    with (
        patch.object(secrets, "choice", dice.choice),
        patch.object(secrets, "randbelow", dice.randrange),
        patch.object(
            secrets, "token_hex", lambda size: f"{dice.getrandbits(size * 8):0{size * 2}x}"
        ),
        patch.object(secrets, "SystemRandom", lambda: dice),
    ):
        # Burr stops after a number of tries here, not after a time, so that he is repeatable.
        options = {"burr_seconds": 60.0}
        account = Session(open_text(text, f"{identifier}.py"), identifier, options=options).run()
    for turn in account["turns"]:
        for crime in turn["crimes"]:
            crime["seconds"] = round(crime["seconds"])
    return account


def tills() -> tuple[list[dict[str, Any]], dict[str, str]]:
    """Return every sample till with its account, and the note each one starts with."""
    with ProcessPoolExecutor(max_workers=4) as workers:
        accounts = list(workers.map(visit, [identifier for identifier, _, _ in TILLS]))
    records, notes = [], {}
    for (identifier, label, about), account in zip(TILLS, accounts, strict=True):
        plates = [plate(account, turns=count) for count in range(len(account["turns"]) + 1)]
        for early in plates[:-1]:
            del early["lamp"]  # Nobody lights the lamp before the visit is over.
        text = (ROOT / "web" / "tills" / f"{identifier}.py").read_text()
        record = {"id": identifier, "name": f"{identifier}.py", "label": label, "about": about}
        records.append({**record, "text": text, "account": account, "plates": plates})
        notes[f"notes/{identifier}.svg"] = banknote(account, turns=0, portraits="/crew/")
    notes["notes/ground.svg"] = ground(str(accounts[0]["serial"]))
    return records, notes


def portraits() -> dict[str, str]:
    """Return everyone's portrait twice: as cut for the note, and coarser for small sizes."""
    files = {}
    for name in get_people():
        if name == "you":
            continue
        cuts = {"": (104, 1.5), "-small": (62, 2.5)} if name != TOGETHER else {}  # No one face.
        for suffix, (lines, step) in cuts.items():
            path = portrait(name, lines=lines, step=step)
            files[f"crew/{name}{suffix}.svg"] = (
                f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {WIDTH:g} {HEIGHT:g}">'
                f'<path id="p" d="{path}"/></svg>\n'
            )
        marks = hand(name)
        files[f"crew/{name}-hand.svg"] = (
            '<svg xmlns="http://www.w3.org/2000/svg" fill="none" stroke="currentColor">'
            f'<path id="signature" d="{marks["signature"]}"/>'
            f'<path id="thumb" d="{marks["thumb"]}"/>'
            f'<path id="punch" d="{PUNCHES.get(name, "")}"/></svg>\n'
        )
    for name in ("validator", "stranger"):  # Who signs the letters in the signature panel.
        files[f"crew/{name}-hand.svg"] = (
            '<svg xmlns="http://www.w3.org/2000/svg" fill="none" stroke="currentColor">'
            f'<path id="signature" d="{hand(name)["signature"]}"/></svg>\n'
        )
    return files


def letters() -> list[dict[str, Any]]:
    """Return the probe's requests with the answers a real miner gave, from the recorded run."""
    log = (ROOT / "docs" / "evidence" / "btauth-probe.txt").read_text()
    answers = {
        title.strip(): int(status)
        for title, status in re.findall(r"^pass  (.+?)\s+(\d{3})$", log, flags=re.MULTILINE)
    }
    return [{**asdict(case), "status": answers[case.title]} for case in CASES]


def outputs() -> dict[str, str]:
    """Return every generated file by its path under web/public."""
    surface = get_surface()
    samples = []
    for identifier, name, label in SAMPLES:
        text = (ROOT / "web" / "samples" / name).read_text()
        result = check_source(text, name)
        samples.append({"id": identifier, "name": name, "label": label, "text": text, **result})
    records, notes = tills()
    catalogs: dict[str, object] = {
        "engine": engine(),
        "samples": samples,
        "tills": records,
        "letters": letters(),
        "crew": [asdict(person) for person in get_people().values()],
        "rules": {
            "sdk_version": surface.version,
            "surface": surface.stats(),
            "rules": [rule.as_dict() for rule in get_rules()],
        },
        "auth-spec": json.loads((PACKAGE / "data" / "auth-spec.json").read_text()),
    }
    texts = {
        f"catalog/{name}.json": json.dumps(payload, separators=(",", ":")) + "\n"
        for name, payload in catalogs.items()
    }
    return {**texts, **notes, **portraits()}


def comparable(name: str, text: str) -> object:
    """Return what has to match. Searches differ a little between Python versions."""
    if name == "catalog/tills.json":
        return [
            (till["text"], till["about"], [turn["ending"] for turn in till["account"]["turns"]])
            for till in json.loads(text)
        ]
    return text


def main() -> None:
    """Write the files, or fail if the committed ones are stale."""
    parser = argparse.ArgumentParser(description="Bundle the engine for the web page.")
    parser.add_argument("--check", action="store_true")
    check = parser.parse_args().check
    for name, text in outputs().items():
        path = PUBLIC / name
        if not check:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text)
        elif not path.exists() or comparable(name, path.read_text()) != comparable(name, text):
            raise SystemExit(f"{path.relative_to(ROOT)} is stale: run `make web-data`")
    print("web catalogs are current" if check else f"wrote {PUBLIC.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
