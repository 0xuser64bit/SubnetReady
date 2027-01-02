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
_IMPORT = re.compile(r"^from (\w+) import validator$", re.MULTILINE)  # In scripts/localnet.py.
_RENAMES = {"gitignore": ".gitignore", "github": ".github"}


def _walk(node: Any, parts: tuple[str, ...] = ()) -> Iterator[tuple[tuple[str, ...], str]]:
    """Yield template paths and texts from an importlib ``Traversable``."""
    for child in sorted(node.iterdir(), key=lambda item: item.name):
        if child.is_dir():
            yield from _walk(child, (*parts, child.name))
        elif child.name.endswith(".tmpl"):
            name = child.name.removesuffix(".tmpl")
            yield (*parts, name), child.read_text(encoding="utf-8")


def _template() -> Any:
    return files("subnetready").joinpath("templates").joinpath("subnet")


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
    for parts, text in _walk(_template()):
        renamed = [package if part == "package" else _RENAMES.get(part, part) for part in parts]
        path = target.joinpath(*renamed)
        path.parent.mkdir(parents=True, exist_ok=True)
        for token, value in (("name", name), ("package", package), ("netuid", str(netuid))):
            text = text.replace(f"@@{token}@@", value)
        path.write_text(text, encoding="utf-8")
        written.append(path)
    return written


def refresh_localnet(root: Path) -> Path | None:
    """Give a subnet made earlier today's ``scripts/localnet.py``, and touch nothing else.

    Returns where the old script was kept, since it may hold edits, or None if it was current.
    """
    if not root.is_dir():
        msg = (
            f"{root} does not exist. Name the folder of a subnet you made earlier, "
            "or leave out --refresh-localnet to create a new one"
        )
        raise ValueError(msg)
    script = root / "scripts" / "localnet.py"
    if not script.is_file():
        msg = f"{root} has no scripts/localnet.py, so `subnetready init` did not make it"
        raise ValueError(msg)
    old = script.read_text(encoding="utf-8")
    package = _IMPORT.search(old)
    if package is None:
        msg = f"{script} is not the script that `subnetready init` writes, so it was left alone"
        raise ValueError(msg)
    source = _template().joinpath("scripts").joinpath("localnet.py.tmpl")
    new = source.read_text(encoding="utf-8").replace("@@package@@", package[1])
    if new == old:
        return None
    kept = script.with_name("localnet.py.old")
    if kept.exists():
        msg = f"{kept} already exists; move it away first"
        raise FileExistsError(msg)
    script.rename(kept)
    script.write_text(new, encoding="utf-8")
    return kept


__all__ = ["create_subnet", "refresh_localnet"]
