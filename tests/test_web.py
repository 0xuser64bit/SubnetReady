"""The committed browser bundle must match the package."""

import json
import re
from collections import Counter
from pathlib import Path

from subnetready.domain.forge.crew import get_crew
from subnetready.domain.probe import CASES
from subnetready.domain.surface import get_surface

CATALOG = Path(__file__).resolve().parents[1] / "web" / "public" / "catalog"
SOURCE = Path(__file__).resolve().parents[1] / "src"


def test_browser_engine_is_the_packaged_engine() -> None:
    engine = json.loads((CATALOG / "engine.json").read_text(encoding="utf-8"))
    for path, text in engine.items():
        assert (SOURCE / path).read_text(encoding="utf-8") == text, "run `make web-data`"
    assert not any("/cli/" in path or "/infrastructure/" in path for path in engine)


def test_page_shows_the_recorded_sdk() -> None:
    rules = json.loads((CATALOG / "rules.json").read_text(encoding="utf-8"))
    assert rules["sdk_version"] == get_surface().version
    page = (CATALOG.parents[1] / "index.html").read_text(encoding="utf-8")
    assert "bittensor {{sdk}}" in page  # Filled in from the same file when the page is built.


def test_unknown_addresses_are_not_the_page() -> None:
    web = CATALOG.parents[1]
    config = json.loads((web / "vercel.json").read_text(encoding="utf-8"))
    assert "rewrites" not in config  # A rewrite to the page would answer 200 for any address.
    for name in ("404.html", "robots.txt", "sitemap.xml"):
        assert (web / "public" / name).is_file()


def test_nothing_on_the_page_shares_an_id_with_the_note_drawn_into_it() -> None:
    web = CATALOG.parents[1]
    page = (web / "index.html").read_text(encoding="utf-8")
    note = (web / "public" / "notes" / "summary.svg").read_text(encoding="utf-8")
    ids = Counter(re.findall(r'\sid="([^"{]+)"', page + note))
    assert [name for name, count in ids.items() if count > 1] == []


def test_the_chain_record_adds_up() -> None:
    record = json.loads((CATALOG / "chain.json").read_text(encoding="utf-8"))
    for shares in record["incentive"].values():
        assert set(shares) == {"oda", *get_crew()}
        assert abs(sum(shares.values()) - 1) < 0.001


def test_every_letter_has_the_answer_a_real_miner_gave() -> None:
    letters = json.loads((CATALOG / "letters.json").read_text(encoding="utf-8"))
    assert [letter["id"] for letter in letters] == [case.id for case in CASES]
    for letter in letters:
        assert (letter["status"] == 200) is letter["accepted"]
