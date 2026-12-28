"""Ensure documentation links point to files that exist.

This keeps the README, contributing guide, changelog and docs from silently
drifting away from the repository structure.
"""

import re
from pathlib import Path

from subnetready.domain.surface import get_surface

_REPO_ROOT = Path(__file__).resolve().parents[1]
_LINK_RE = re.compile(r"\[[^\]]+\]\(([^)]+)\)")


def _sorted_docs() -> list[Path]:
    return sorted((_REPO_ROOT / "docs").rglob("*.md"))


def _markdown_files() -> list[Path]:
    root_docs = [_REPO_ROOT / name for name in ("README.md", "CONTRIBUTING.md", "CHANGELOG.md")]
    return [*root_docs, *_sorted_docs()]


def test_documented_paths_exist() -> None:
    broken: list[str] = []
    for path in _markdown_files():
        text = path.read_text(encoding="utf-8")
        for target in _LINK_RE.findall(text):
            if "://" in target or target.startswith(("#", "mailto:")):
                continue
            clean = target.split("#", 1)[0].strip()
            if not clean:
                continue
            resolved = (path.parent / clean).resolve()
            if not resolved.exists():
                broken.append(f"{path.relative_to(_REPO_ROOT)} -> {target}")
    assert not broken, "Broken documentation links:\n" + "\n".join(broken)


def test_the_readme_names_the_recorded_sdk() -> None:
    text = (_REPO_ROOT / "README.md").read_text(encoding="utf-8")
    versions = set(re.findall(r"\b11\.\d+\.\d+\b", text))
    assert versions == {get_surface().version}
