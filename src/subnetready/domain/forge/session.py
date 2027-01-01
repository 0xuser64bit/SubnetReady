"""One sitting with a till: a visit, a night of engraving, and notes passed by hand.

The command line runs this in a separate process and the web page in a worker, so both see
the same crew do the same things.
"""

import json
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

from subnetready.domain.forge.confession import account, crime_dict, turn_dict
from subnetready.domain.forge.shapes import show
from subnetready.domain.forge.shop import Crime, Ending, Night, Shop, Visit
from subnetready.domain.forge.till import Outcome, Till, open_till

Listener = Callable[[dict[str, Any]], None]


@dataclass(slots=True)
class Session:
    """Keeps the till open between requests."""

    reopen: Callable[[], Till]
    module: str
    tell: Listener = lambda _: None
    options: dict[str, Any] = field(default_factory=dict)
    shop: Shop = field(init=False)
    visit: Visit | None = field(init=False, default=None)
    night: Night | None = field(init=False, default=None)

    def __post_init__(self) -> None:
        """Open the till."""
        self.shop = Shop(self.reopen, tell=self._pass_on, **self.options)

    def _pass_on(self, event: dict[str, Any]) -> None:
        if "turn" in event:
            event = {**event, "turn": turn_dict(event["turn"], self.shop.till)}
        self.tell(event)

    def run(self) -> dict[str, Any]:
        """Let the whole crew try, and return the account."""
        self.visit = self.shop.run()
        return account(self.visit, module=self.module)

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
            line_text=exhibit.text, error=payment.error,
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


def open_text(source: str, name: str, **options: Any) -> Callable[[], Till]:
    """Return a function that loads a till from text, as new each time."""
    code = compile(source, name, "exec")

    def reopen() -> Till:
        namespace: dict[str, Any] = {"__name__": name.removesuffix(".py"), "__file__": name}
        exec(code, namespace)
        return open_till(namespace, source, name, **options)

    return reopen


__all__ = ["Session", "open_text"]
