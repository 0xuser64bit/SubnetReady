"""Bundle the engine for the browser playground.

The playground runs the same Python as the CLI, inside Pyodide. This script
writes the domain package, its data, and pre-computed results for the example
files, so the page has something true to show before Pyodide has loaded.

    uv run python scripts/build_web.py [--check]
"""

import argparse
import json
from pathlib import Path

from subnetready.domain.catalog import get_rules
from subnetready.domain.mcp import check_source
from subnetready.domain.surface import get_surface

ROOT = Path(__file__).resolve().parents[1]
PACKAGE = ROOT / "src" / "subnetready"
OUTPUT = ROOT / "web" / "public" / "catalog"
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
        *PACKAGE.glob("domain/*.py"),
    ]
    return {path.relative_to(ROOT / "src").as_posix(): path.read_text() for path in sorted(paths)}


def outputs() -> dict[str, object]:
    """Return every generated file by name."""
    surface = get_surface()
    samples = []
    for identifier, name, label in SAMPLES:
        text = (ROOT / "web" / "samples" / name).read_text()
        result = check_source(text, name)
        samples.append({"id": identifier, "name": name, "label": label, "text": text, **result})
    return {
        "engine.json": engine(),
        "samples.json": samples,
        "rules.json": {
            "sdk_version": surface.version,
            "surface": surface.stats(),
            "rules": [rule.as_dict() for rule in get_rules()],
        },
        "auth-spec.json": json.loads((PACKAGE / "data" / "auth-spec.json").read_text()),
    }


def main() -> None:
    """Write the files, or fail if the committed ones are stale."""
    parser = argparse.ArgumentParser(description="Bundle the engine for the web playground.")
    parser.add_argument("--check", action="store_true")
    check = parser.parse_args().check
    OUTPUT.mkdir(parents=True, exist_ok=True)
    for name, payload in outputs().items():
        text = json.dumps(payload, separators=(",", ":")) + "\n"
        path = OUTPUT / name
        if check and (not path.exists() or path.read_text() != text):
            raise SystemExit(f"{path.relative_to(ROOT)} is stale: run `make web-data`")
        if not check:
            path.write_text(text)
    print("web catalogs are current" if check else f"wrote {OUTPUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
