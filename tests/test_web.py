"""The committed browser bundle must match the package."""

import json
from pathlib import Path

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
