"""The child process that loads a till and lets the crew at it.

This is the only part of SubnetReady that runs a project's own code. It gets one file that
the user named, runs with that project's Python, and reports as JSON, one event per line.
Nothing here may import more than the standard library and ``subnetready.domain``, because
the project's environment has neither Typer nor Rich.
"""

import importlib
import importlib.util
import json
import os
import sys
import traceback
from collections.abc import Callable
from typing import Any

from subnetready.domain.forge.mend import CannotMend
from subnetready.domain.forge.session import Session, open_text
from subnetready.domain.forge.till import MissingPart, Till, TillError, open_till

SLICE = 0.5
BOM = "\ufeff"  # Some editors on Windows start a file with it. Python's parser does not.


def main() -> None:
    """Read the order from the command line, and work."""
    order = json.loads(sys.argv[-1])
    # Whatever the project prints goes nowhere, or to stderr. Our events keep the real stdout.
    out = os.fdopen(os.dup(1), "w", encoding="utf-8")
    os.dup2(2 if order["show_output"] else os.open(os.devnull, os.O_WRONLY), 1)
    if not order["show_output"]:
        os.dup2(1, 2)

    def tell(event: dict[str, Any]) -> None:
        out.write(json.dumps(event) + "\n")
        out.flush()

    try:
        _work(order, tell)
    except MissingPart as error:
        tell({"type": "missing", "message": str(error)})
    except TillError as error:
        tell({"type": "error", "message": str(error)})
    except BaseException as error:  # The project's own failure, which the user has to see.
        last = traceback.extract_tb(error.__traceback__)[-1:]
        where = f" ({last[0].filename}:{last[0].lineno})" if last else ""
        detail = f"{type(error).__name__}: {error}{where}"
        kind = "import" if isinstance(error, ImportError) else "error"
        tell({"type": kind, "message": detail})


def _work(order: dict[str, Any], tell: Callable[[dict[str, Any]], None]) -> None:
    sys.path.insert(0, order["root"])
    module = importlib.import_module(order["module"])
    with open(order["path"], encoding="utf-8", newline="") as file:  # Line ends as they are.
        source = file.read().removeprefix(BOM)
    name = os.path.basename(order["path"])
    opened = False

    def reopen() -> Till:
        nonlocal opened
        loaded = _again(order["module"], order["path"]) if opened else module
        opened = True
        return open_till(vars(loaded), source, name, **order["till"])

    options = dict(order["shop"])
    options["allow"] = frozenset(options["allow"])
    if order["guest"]:
        options["guest"] = _guest(order["guest"])
    session = Session(reopen, module=order["module"], tell=tell, options=options)
    session.run()
    spent = 0.0
    while spent < order["night"]:
        progress = session.engrave(min(SLICE, order["night"] - spent))
        spent += SLICE
        progress.pop("account", None)
        tell(progress)
    account = session.account()
    if order["mend"]:
        tell({"type": "counted", "account": account})  # A freeze from here on cannot lose it.
        account["mended"] = _mend(session, vars(module), name, order["till"])
    tell({"type": "closed", "account": account})


def _mend(
    session: Session, like: dict[str, Any], name: str, options: dict[str, Any]
) -> dict[str, Any]:
    def load(text: str) -> Callable[[], Till]:
        return open_text(text, name, like, **options)

    try:
        mended = session.mend(load)
        before, after = session.account(), session.inspect(mended["text"], load)
        if not (after["sound"] or _standing(after) > _standing(before)):
            return {"failed": "Checks were tried, and the crew got as much as before."}
        return {**mended, "after": after}
    except CannotMend as error:
        return {"failed": str(error)}
    except Exception as error:
        return {"failed": f"The repair did not work out: {type(error).__name__}: {error}"}


def _standing(account: dict[str, Any]) -> tuple[int, int]:
    """Say how a till is doing: what its note is worth, and then how little still works."""
    return account["face_value"], -sum(len(turn["crimes"]) for turn in account["turns"])


def _again(name: str, path: str) -> Any:
    """Load the file a second time, without replacing the module that is in use."""
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        msg = f"cannot load {path} twice"
        raise ImportError(msg)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _guest(path: str) -> Callable[[Any], Any]:
    function = getattr(_again("subnetready_guest", path), "forge", None)
    if not callable(function):
        msg = f"{path} has no function forge(question) that returns a fake answer"
        raise TillError(msg)
    found: Callable[[Any], Any] = function
    return found


__all__ = ["main"]
