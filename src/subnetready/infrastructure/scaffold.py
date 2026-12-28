"""Write the bundled v11 subnet starter to disk."""

import keyword
import re
import sys
from collections.abc import Iterator
from importlib.resources import files
from pathlib import Path
from typing import Any

_NAME = re.compile(r"[a-z][a-z0-9]*(?:-[a-z0-9]+)*")
# Packages the generated subnet imports, and directories it creates.
_TAKEN = {"bittensor", "fastapi", "httpx", "pydantic", "pytest", "uvicorn", "scripts", "tests"}
_RENAMES = {"gitignore": ".gitignore", "github": ".github"}


def _walk(node: Any, parts: tuple[str, ...] = ()) -> Iterator[tuple[tuple[str, ...], str]]:
    """Yield template paths and texts from an importlib ``Traversable``."""
    for child in sorted(node.iterdir(), key=lambda item: item.name):
        if child.is_dir():
            yield from _walk(child, (*parts, child.name))
        elif child.name.endswith(".tmpl"):
            name = child.name.removesuffix(".tmpl")
            yield (*parts, name), child.read_text(encoding="utf-8")


def create_subnet(target: Path, *, netuid: int) -> list[Path]:
    """Create a subnet project at ``target`` and return the files written.

    Refuses to touch a directory that already has content.
    """
    name = target.name
    if not _NAME.fullmatch(name):
        msg = f"{name!r} is not a valid name: use lowercase letters, digits and single hyphens"
        raise ValueError(msg)
    package = name.replace("-", "_")
    if package in _TAKEN or keyword.iskeyword(package) or package in sys.stdlib_module_names:
        msg = f"{name!r} would hide a Python module the subnet needs; choose another name"
        raise ValueError(msg)
    if target.exists() and (not target.is_dir() or any(target.iterdir())):
        msg = f"{target} already exists and is not empty"
        raise FileExistsError(msg)
    written: list[Path] = []
    for parts, text in _walk(files("subnetready").joinpath("templates").joinpath("subnet")):
        renamed = [package if part == "package" else _RENAMES.get(part, part) for part in parts]
        path = target.joinpath(*renamed)
        path.parent.mkdir(parents=True, exist_ok=True)
        for token, value in (("name", name), ("package", package), ("netuid", str(netuid))):
            text = text.replace(f"@@{token}@@", value)
        path.write_text(text, encoding="utf-8")
        written.append(path)
    return written


__all__ = ["create_subnet"]
