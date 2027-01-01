"""One sitting with a till: a visit, a night of engraving, and notes passed by hand.

The command line runs this in a separate process and the web page in a worker, so both see
the same crew do the same things.
"""

import json
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from typing import Any

from subnetready.domain.forge.confession import account, crime_dict, turn_dict
from subnetready.domain.forge.mend import CannotMend, mend
from subnetready.domain.forge.note import banknote, plate
from subnetready.domain.forge.shapes import show
from subnetready.domain.forge.shop import Crime, Ending, Night, Shop, Visit
from subnetready.domain.forge.till import Outcome, Till, open_till

Listener = Callable[[dict[str, Any]], None]
MENDING_SECONDS = 0.5  # Checks cannot stop Burr, so he need not stay for long.


@dataclass(slots=True)
class Session:
    """Keeps the till open between requests."""

    reopen: Callable[[], Till]
    module: str
    tell: Listener = lambda _: None
    options: dict[str, Any] = field(default_factory=dict)
    plates: bool = False  # Whether to say after each turn how the banknote has changed.
    shop: Shop = field(init=False)
    visit: Visit | None = field(init=False, default=None)
    night: Night | None = field(init=False, default=None)

    def __post_init__(self) -> None:
        """Open the till."""
        self.shop = Shop(self.reopen, tell=self._pass_on, **self.options)

    def _pass_on(self, event: dict[str, Any]) -> None:
        if "visit" in event:
            visit = event["visit"]
            turn = turn_dict(visit, len(visit.turns) - 1)
            event = {"type": "turn", "forger": event["forger"], "turn": turn}
            if self.plates:
                event["plate"] = plate(account(visit, module=self.module))
        self.tell(event)

    def run(self) -> dict[str, Any]:
        """Let the whole crew try, and return the account."""
        self.visit = self.shop.run()
        return account(self.visit, module=self.module)

    def mend(self, load: Callable[[str], Callable[[], Till]]) -> dict[str, Any]:
        """Close what checks can close, and say who each one stops.

        ``load`` opens a till from its text. The whole crew visits the new text before it is
        offered, and ``after`` is that account: a repair has to be worth something.
        """
        visit = self.visit or self.shop.run()
        options = {**self.options, "tell": self._note_only}
        trying = {**options, "burr_seconds": MENDING_SECONDS}
        trying.pop("guest", None)
        mended = mend(visit, load, trying)
        options["stuck"] = mended.stuck  # What the checks stop is tried again, and not assumed.
        after = account(Shop(load(mended.text), **options).run(), module=self.module)
        if not (after["sound"] or _standing(after) > _standing(self.account())):
            msg = "Checks were tried, and the crew got as much as before."
            raise CannotMend(msg)
        return {
            "text": mended.text,
            "checks": list(mended.checks),
            "unseeded": mended.unseeded,
            "after": after,
        }

    def _note_only(self, event: dict[str, Any]) -> None:
        """Pass on signs of life from a visit that is only part of the mending."""
        if event["type"] in {"note", "asked"}:
            self.tell(event)

    def engrave(self, seconds: float) -> dict[str, Any]:
        """Let Burr go on. Returns his progress, and a new account when he was paid."""
        if self.visit is None or not self.visit.honest_is_paid:
            return {"type": "plate", "tries": 0, "share": 0.0, "answer": "", "sold": False}
        if self.night is None:
            self.night = Night(self.shop, self.visit)
        progress = self.night.work(seconds)
        self.visit = self.night.visit
        if progress["sold"]:
            progress["account"] = self.account()
        return progress

    def account(self) -> dict[str, Any]:
        """Return the account as it stands, Burr's late work included."""
        if self.visit is None:
            return self.run()
        return account(self.visit, module=self.module)

    def plate(self) -> dict[str, Any]:
        """Return the parts of the banknote that the visit changed."""
        return plate(self.account())

    def note(self, *, turns: int | None = None, portraits: str | None = None) -> str:
        """Print the banknote as it stands, or as it was before anybody came."""
        visit = self.visit or Visit(self.shop.till, (), 1.0, 0, 0)
        return banknote(account(visit, module=self.module), turns=turns, portraits=portraits)

    def question(self) -> str:
        """Return the question on the counter, as a miner sees it."""
        return show(self.shop.questions[0].seen, 2000) if self.shop.questions else ""

    def slip(self, text: str) -> dict[str, Any]:
        """Score a note written by hand. Text that is valid JSON is sent as what it means."""
        question = self.shop.questions[0]
        try:
            answer = json.loads(text)
        except ValueError:
            answer = text
        payment = self.shop.till.pay(question.challenge, answer)
        ending = Ending(payment.outcome.value)
        right = answer == question.honest
        share = max(payment.amount, 0.0) / question.worth if question.worth > 0 else 0.0
        if payment.outcome is not Outcome.PAID:
            share = 0.0
        exhibit = self.shop.till.examine(question.challenge, answer)
        crime = Crime(
            "you", ending, "a note written by hand", "guest", question, answer,
            share=share, hits=int(share > 0), tried=1, line=exhibit.line,
            line_text=exhibit.text, file=exhibit.file, error=payment.error,
        )  # fmt: skip
        caught = ending is Ending.REFUSED or (ending is Ending.PAID and right)
        return {
            **({} if caught else crime_dict(crime, self.shop.till)),
            "ending": ending.value,
            "right": right,
            "share": share,
            "line": exhibit.line,
            "line_text": exhibit.text,
            "error": payment.error,
            "says": crime.says(),
        }


def _standing(account: dict[str, Any]) -> tuple[int, int]:
    """Say how a till is doing: what its note is worth, and then how little still works."""
    return account["face_value"], -sum(len(turn["crimes"]) for turn in account["turns"])


def open_text(
    source: str, name: str, like: Mapping[str, Any] | None = None, **options: Any
) -> Callable[[], Till]:
    """Return a function that loads a till from text, as new each time.

    ``like`` is the namespace of a module, whose place in its package the text then takes.
    """
    code = compile(source, name, "exec")
    home = like or {}
    place = {key: home[key] for key in ("__name__", "__package__", "__file__") if key in home}

    def reopen() -> Till:
        namespace: dict[str, Any] = {"__name__": name.removesuffix(".py"), "__file__": name}
        namespace |= place
        exec(code, namespace)
        return open_till(namespace, source, name, **options)

    return reopen


__all__ = ["Session", "open_text"]
