"""Find a till in a project, and run the crew against it in a separate process."""

import json
import os
import queue
import subprocess
import sys
import threading
from collections.abc import Callable, Generator
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import subnetready
from subnetready.domain.forge.crew import get_turns
from subnetready.domain.forge.draft import draft
from subnetready.infrastructure.scan import ConfigError, read_settings
from subnetready.infrastructure.teller import BOM

LOADING_SECONDS = 300.0
STALL_SECONDS = 10.0
MAX_RESTARTS = 4

# The project's Python does not have SubnetReady installed, and must not see the packages
# next to it, so the child is given exactly one package by its location.
_BOOT = """
import importlib.util as util, sys
spec = util.spec_from_file_location("subnetready", sys.argv[1] + "/__init__.py",
                                    submodule_search_locations=[sys.argv[1]])
sys.modules["subnetready"] = module = util.module_from_spec(spec)
spec.loader.exec_module(module)
from subnetready.infrastructure.teller import main
main()
"""


class ForgeError(RuntimeError):
    """The crew could not start, or the project's code failed. The message says why."""


@dataclass(frozen=True, slots=True)
class Place:
    """Where a till lives and how its project would import it."""

    path: Path
    root: Path
    module: str


@dataclass(frozen=True, slots=True)
class Order:
    """Everything the crew needs to know before they set off."""

    place: Place
    python: Path
    till: dict[str, Any] = field(default_factory=dict)
    tolerate: float = 0.05
    allow: tuple[str, ...] = ()
    guest: Path | None = None
    night: float = 0.0
    show_output: bool = False
    mend: bool = False


@dataclass(frozen=True, slots=True)
class ForgeConfig:
    """``[tool.subnetready.forge]`` in the project's ``pyproject.toml``."""

    till: str | None = None
    score: str | None = None
    timeout: float = 12.0
    tolerate: float = 0.05
    allow: tuple[str, ...] = ()
    errors_score_zero: bool = False


def load_forge_config(root: Path) -> ForgeConfig:
    """Read the crew's settings, and refuse ones that would be ignored."""
    path, table = read_settings(root)
    section = table.get("forge", {})
    kinds: dict[str, tuple[type, ...]] = {
        "till": (str,),
        "score": (str,),
        "timeout": (int, float),
        "tolerate": (int, float),
        "allow": (list,),
        "errors-score-zero": (bool,),
    }
    if not isinstance(section, dict):
        msg = f"{path}: tool.subnetready.forge must be a table"
        raise ConfigError(msg)
    for key, value in section.items():
        if key not in kinds:
            msg = f"{path}: unknown setting in [tool.subnetready.forge]: {key}"
            raise ConfigError(msg)
        if not isinstance(value, kinds[key]) or (key != "errors-score-zero" and value is True):
            msg = f"{path}: {key} in [tool.subnetready.forge] has the wrong type"
            raise ConfigError(msg)
    values = {key.replace("-", "_"): value for key, value in section.items()}
    if unknown := sorted({str(name) for name in values.get("allow", [])} - set(get_turns())):
        msg = f"{path}: nobody called {', '.join(unknown)} in allow: {', '.join(get_turns())}"
        raise ConfigError(msg)
    values["allow"] = tuple(values.get("allow", []))
    return ForgeConfig(**values)


def find_till(path: Path) -> Place:
    """Work out the module name of a file from the packages around it."""
    path = path.resolve()
    if not path.is_file() or path.suffix != ".py":
        msg = f"{path} is not a Python file"
        raise ForgeError(msg)
    parts, root = [path.stem], path.parent
    while (root / "__init__.py").exists():
        parts.insert(0, root.name)
        root = root.parent
    if not all(part.isidentifier() for part in parts):
        msg = f"{'.'.join(parts)} is not a name Python can import"
        raise ForgeError(msg)
    return Place(path, root, ".".join(parts))


def write_draft(place: Place, target: Path, score: str | None) -> None:
    """Write a till around the scoring function in a file, which is read and not run."""
    try:
        text = draft(place.path.read_text(encoding="utf-8"), place.module, target.name, score=score)
    except (SyntaxError, ValueError) as error:
        msg = f"{place.path.name}: {error}"
        raise ForgeError(msg) from error
    try:
        with target.open("x", encoding="utf-8") as file:  # Never over somebody's work.
            file.write(text)
    except OSError as error:
        msg = f"cannot write {target}: {error.strerror}"
        raise ForgeError(msg) from error


def write_mended(place: Place, before: str, after: str) -> None:
    """Replace a till with its mended text, unless somebody changed it in the meantime."""
    try:
        if place.path.read_bytes().decode("utf-8") != before:
            msg = f"{place.path.name} changed while the crew was inside, so it was not written"
            raise ForgeError(msg)
        with place.path.open("w", encoding="utf-8", newline="") as file:
            file.write(BOM + after if before.startswith(BOM) else after)
    except OSError as error:
        msg = f"cannot write {place.path}: {error.strerror}"
        raise ForgeError(msg) from error


def find_python(start: Path) -> Path:
    """Return the project's own Python: a nearby ``.venv``, the active one, or this one."""
    inside = Path("Scripts/python.exe") if os.name == "nt" else Path("bin/python")
    for folder in (start, *start.parents):
        for name in (".venv", "venv"):
            if (folder / name / inside).exists():
                return folder / name / inside
        if (folder / ".git").exists():
            break
    active = os.environ.get("VIRTUAL_ENV")
    if active and (Path(active) / inside).exists():
        return Path(active) / inside
    return Path(sys.executable)


def send_the_crew(order: Order, tell: Callable[[dict[str, Any]], None]) -> dict[str, Any]:
    """Run a visit and return the account, starting again when one note freezes the till."""
    stuck: dict[str, float] = {}
    for _ in range(MAX_RESTARTS + 1):
        account, froze = _one_visit(order, stuck, tell)
        if account is not None:
            return account
        if not froze or froze in stuck:
            break
        stuck[froze] = STALL_SECONDS
        tell({"type": "stall", "how": froze, "seconds": STALL_SECONDS})
    msg = "the scoring function keeps freezing, so the visit could not be finished"
    raise ForgeError(msg)


def _one_visit(
    order: Order, stuck: dict[str, float], tell: Callable[[dict[str, Any]], None]
) -> tuple[dict[str, Any] | None, str]:
    """Return the account, or the note after which nothing more was heard."""
    child = _start(order, stuck)
    last = ""
    counted: dict[str, Any] | None = None
    limit = {"seconds": LOADING_SECONDS}
    events = _events(child, limit)
    try:
        for event in events:
            kind = event["type"]
            if kind == "closed":
                account: dict[str, Any] = event["account"]
                return account, ""
            if kind == "counted":
                counted = event["account"]
                continue
            if kind == "import":
                msg = (
                    f"{order.place.path.name} could not be loaded: {event['message']}\n"
                    f"It was run with {order.python}. Name another with --python."
                )
                raise ForgeError(msg)
            if kind == "missing":
                msg = (
                    f"{event['message']}\nIf that is not the place for it, add --draft till.py to "
                    "have a file written around your scoring function, for you to fill in."
                )
                raise ForgeError(msg)
            if kind == "error":
                raise ForgeError(event["message"])
            if kind == "honest":
                # An honest answer may take a while. A refusal should not take much longer.
                limit["seconds"] = max(STALL_SECONDS, 4 * event["solving"])
            last = event["how"] if kind == "note" else last
            tell(event)
    except ForgeError:
        if counted is None:
            raise
    finally:
        events.close()
        child.wait()
        if child.stdout is not None:
            child.stdout.close()
    if counted is not None:
        counted["mended"] = {"failed": "The scoring froze or stopped while it was being mended."}
        return counted, ""
    if limit["seconds"] == LOADING_SECONDS:
        msg = f"{order.place.path.name} did not answer an honest question"
        raise ForgeError(msg)
    return None, last


def _start(order: Order, stuck: dict[str, float]) -> "subprocess.Popen[str]":
    message = {
        "path": str(order.place.path),
        "root": str(order.place.root),
        "module": order.place.module,
        "till": order.till,
        "shop": {"tolerate": order.tolerate, "allow": list(order.allow), "stuck": stuck},
        "guest": str(order.guest.resolve()) if order.guest else "",
        "night": order.night,
        "show_output": order.show_output,
        "mend": order.mend,
    }
    package = Path(subnetready.__file__).parent
    # Without bytecode (-B), the project stays as it was, and no repair is too quick to be seen:
    # Python takes a file of the same size, changed within the same second, for the old one.
    command = [str(order.python), "-B", "-c", _BOOT, str(package), json.dumps(message)]
    try:
        return subprocess.Popen(command, stdout=subprocess.PIPE, text=True, encoding="utf-8")
    except OSError as error:
        msg = f"cannot run {order.python}: {error.strerror}"
        raise ForgeError(msg) from error


def _events(
    child: "subprocess.Popen[str]", limit: dict[str, float]
) -> Generator[dict[str, Any], None, None]:
    """Yield events until the child is done, or says nothing for too long."""
    lines: queue.Queue[str | None] = queue.Queue()

    def read() -> None:
        assert child.stdout is not None
        for line in child.stdout:
            lines.put(line)
        lines.put(None)

    reader = threading.Thread(target=read, daemon=True)
    reader.start()
    try:
        while True:
            try:
                line = lines.get(timeout=limit["seconds"])
            except queue.Empty:
                return
            if line is None:
                if child.wait() != 0:
                    msg = f"the process running the till stopped with code {child.returncode}"
                    raise ForgeError(msg)
                return
            yield json.loads(line)
    finally:
        child.kill()
        reader.join(timeout=5)  # The pipe may only be closed once nobody is reading it.


__all__ = [
    "ForgeConfig",
    "ForgeError",
    "Order",
    "Place",
    "find_python",
    "find_till",
    "load_forge_config",
    "send_the_crew",
    "write_draft",
    "write_mended",
]
