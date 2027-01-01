"""The window, as the web page sees it: text in, JSON out.

The page runs this inside Pyodide. Everything a visitor can do is one method here, so the
page's own code never has to know how a visit works.
"""

import json
import traceback
from collections.abc import Callable
from typing import Any

from subnetready.domain.forge.mend import CannotMend
from subnetready.domain.forge.session import Session, open_text
from subnetready.domain.forge.till import TillError

# A browser is slower than a command line, and somebody is watching.
OPTIONS: dict[str, Any] = {"burr_seconds": 1.5}


class Booth:
    """One browser tab's visit. Each method returns JSON, as Pyodide passes text best."""

    def __init__(self, emit: Callable[[str], None], portraits: str = "/crew/") -> None:
        """``emit`` receives every event while the visit is going on."""
        self._emit = emit
        self._portraits = portraits
        self._session: Session | None = None

    def visit(self, source: str, name: str, stuck: str = "{}") -> str:
        """Open a till from its text and let the whole crew try."""
        self._session = None
        try:
            session = Session(
                open_text(source, name),
                name.removesuffix(".py"),
                tell=lambda event: self._emit(json.dumps(event)),
                options={**OPTIONS, "stuck": json.loads(stuck)},
                plates=True,
            )
            blank = session.note(turns=0, portraits=self._portraits)
            self._emit(json.dumps({"type": "blank", "note": blank}))
            account = session.run()
        except TillError as error:
            return json.dumps({"failed": str(error)})
        except BaseException as error:  # Whatever the visitor's own code raises, or exits with.
            return json.dumps({"failed": _blame(error, name)})
        self._session = session
        return json.dumps({"account": account, "question": session.question()})

    def engrave(self, seconds: float) -> str:
        """Let Burr go on for a moment."""
        if self._session is None:
            return json.dumps(
                {"type": "plate", "tries": 0, "share": 0, "answer": "", "sold": False}
            )
        progress = self._session.engrave(seconds)
        if progress["sold"]:
            progress["plate"] = self._session.plate()
        return json.dumps(progress)

    def slip(self, text: str) -> str:
        """Score a note the visitor wrote."""
        if self._session is None:
            return json.dumps({"failed": "Let the crew in first. The window opens with them."})
        return json.dumps(self._session.slip(text))

    def mend(self) -> str:
        """Return the visitor's code with what checks can close closed, or why it is not."""
        if self._session is None:
            return json.dumps({"failed": "Let the crew in first. Oda mends what they find."})
        name = self._session.shop.till.name
        try:
            return json.dumps(self._session.mend(lambda text: open_text(text, name)))
        except CannotMend as error:
            return json.dumps({"failed": str(error)})
        except BaseException as error:  # Their code runs while it is being mended.
            return json.dumps({"failed": _blame(error, name)})

    def note(self) -> str:
        """Return the finished note, with its portrait inside, to be kept."""
        return json.dumps("" if self._session is None else self._session.note())


def _blame(error: BaseException, name: str) -> str:
    """Say what went wrong and on which of the visitor's lines."""
    if isinstance(error, SyntaxError):
        return f"{name} does not parse: {error.msg} on line {error.lineno}"
    if isinstance(error, ModuleNotFoundError):
        return (
            f"{name} needs {error.name}, which this page does not have. The command line uses "
            "your project's own packages."
        )
    lines = [f.lineno for f in traceback.extract_tb(error.__traceback__) if f.filename == name]
    where = f" on line {lines[-1]}" if lines else ""
    return f"{name} raised {type(error).__name__}: {error}{where}"


__all__ = ["Booth"]
