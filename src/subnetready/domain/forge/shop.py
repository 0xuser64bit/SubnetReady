"""One visit: seven forgers, one window, and an account of who was paid."""

import linecache
import random
import time
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field, replace
from enum import Enum
from typing import Any

from subnetready.domain.forge.burr import Burr, Plate, fit
from subnetready.domain.forge.crew import (
    JAMS,
    SKIP,
    TOGETHER,
    TRICKS,
    Question,
    Trick,
    get_crew,
    get_people,
    together,
)
from subnetready.domain.forge.hester import FRESH, old_answers, remembers, same_sequence
from subnetready.domain.forge.shapes import filled, has, rubbish, show, with_text
from subnetready.domain.forge.till import ROOM, Outcome, Payment, Till, TillError, wire

QUESTIONS = 8
TOLERATE = 0.05
JAM_SECONDS = 1.0
# Small steps first: a careless regular expression can double its time with every character.
JAM_SIZES = (8, 16, *range(18, 33), 48, *(2**power for power in range(6, 18)))
QUICK_TRIES = 12000
GOOD_MONEY = 0.5  # Burr stops looking once a plate earns this share of honest pay.
QUICK_SECONDS = 2.0
# Two or three are outnumbered by the honest miners in the room. Five outnumber them.
GANGS = {2: "two", 3: "three", 5: "five"}

#: Receives a dict with a ``type``: open, asked, honest, window, note, turn or plate.
Tell = Callable[[dict[str, Any]], None]


class Ending(str, Enum):
    """How a visit to the window ended, worst first."""

    POISONED = "poisoned"
    PAID = "paid"
    BROKE = "broke"
    JAMMED = "jammed"
    TIPPED = "tipped"
    REFUSED = "refused"


#: Endings that mean the scoring has to change. ``tipped`` is only a remark.
CRIMES = frozenset({Ending.POISONED, Ending.PAID, Ending.BROKE, Ending.JAMMED})
_ORDER = {ending: index for index, ending in enumerate(Ending)}


@dataclass(frozen=True, slots=True)
class Crime:
    """One fake answer that worked, with what is needed to show it again."""

    forger: str
    ending: Ending
    how: str
    weakness: str
    question: Question
    answer: Any
    share: float = 0.0
    hits: int = 0
    tried: int = 0
    seconds: float | None = None
    expr: str | None = None
    line: int | None = None
    line_text: str = ""
    file: str = ""
    error: str = ""
    took: float = 0.0
    tries: int = 0
    same_as: str = ""
    copies: int = 1  # How many of the crew sent it at once.

    def says(self) -> str:
        """Return the forger's own account."""
        line = get_people()[self.forger].says[self.ending.value]
        words = share_words(self.share)
        if self.forger == TOGETHER:
            words = words.replace("the honest miner", "all the honest miners")
        return line.replace("{how}", self.how).replace("{share}", words)


@dataclass(frozen=True, slots=True)
class Turn:
    """What one forger achieved."""

    forger: str
    ending: Ending
    crimes: tuple[Crime, ...] = ()
    tries: int = 0
    allowed: bool = False

    @property
    def share(self) -> float:
        """Return the best pay for fake work, as a share of honest pay."""
        return max((c.share for c in self.crimes if c.ending is Ending.PAID), default=0.0)

    def says(self) -> str:
        """Return what the forger has to say about it."""
        if self.crimes:
            return self.crimes[0].says()
        return get_people()[self.forger].says["refused"]


@dataclass(frozen=True, slots=True)
class Visit:
    """The whole account."""

    till: Till
    turns: tuple[Turn, ...]
    worth: float
    honest_hits: int
    questions: int

    @property
    def honest_is_paid(self) -> bool:
        """Whether real work earned anything at all."""
        return self.worth > 0

    @property
    def crimes(self) -> tuple[Crime, ...]:
        """Return every crime that has to be fixed, in the order it was committed."""
        turns = (turn for turn in self.turns if not turn.allowed)
        return tuple(c for turn in turns for c in turn.crimes if c.ending in CRIMES)

    @property
    def sound(self) -> bool:
        """Whether the honest miner was paid and nobody else was."""
        return self.honest_is_paid and not self.crimes

    @property
    def face_value(self) -> int:
        """Out of 100 paid to the honest miner and the crew, how much bought real work.

        A score that is not finite makes the SDK refuse the whole weight set, so nobody is
        paid and the note is worth nothing.
        """
        turns = [turn for turn in self.turns if not turn.allowed]
        if not self.honest_is_paid or any(turn.ending is Ending.POISONED for turn in turns):
            return 0
        return round(100 / (1 + sum(turn.share for turn in turns)))

    @property
    def on_the_money(self) -> str:
        """Name whoever is paid most: the face that belongs on the note."""
        turns = [turn for turn in self.turns if not turn.allowed]
        if poisoner := next((t for t in turns if t.ending is Ending.POISONED), None):
            return poisoner.forger
        alone = [turn for turn in turns if turn.forger != TOGETHER]  # A group has no one face.
        best = max(alone, key=lambda turn: turn.share, default=None)
        if best is not None and (best.share >= 1 or (not self.honest_is_paid and best.share > 0)):
            return best.forger
        return "oda"


def share_words(share: float) -> str:
    """Say a share of honest pay in words."""
    if share > 1.005:
        return f"{share:.2f} times what the honest miner got"
    if share >= 0.995:
        return "exactly what the honest miner got"
    return f"{max(round(share * 100), 1)}% of what the honest miner got"


def ask(till: Till, count: int, tell: Tell = lambda _: None) -> list[Question]:
    """Draw questions, have them answered honestly, and see what honest work is paid."""
    questions = []
    for number in range(count):
        tell({"type": "asked", "number": number + 1})
        challenge = till.new_challenge()
        answer = till.solve(challenge)
        try:
            honest = wire(answer)
        except (TypeError, ValueError) as error:
            msg = f"solve() returned something that cannot be sent as JSON: {error}"
            raise TillError(msg) from error
        payment = till.pay(challenge, honest)
        if payment.outcome in (Outcome.BROKE, Outcome.POISONED):
            detail = payment.error or "the score is not a finite number"
            msg = f"{till.score_name}() fails on an honest answer: {detail}"
            raise TillError(msg)
        questions.append(Question(challenge, till.seen_by_miner(challenge), honest, payment.amount))
    return questions


@dataclass(slots=True)
class Shop:
    """Runs the visit and tells a listener about each step."""

    reopen: Callable[[], Till]
    tell: Tell = lambda _: None
    tolerate: float = TOLERATE
    allow: frozenset[str] = frozenset()
    seed: int = 11
    guest: Callable[[Any], Any] | None = None
    stuck: dict[str, float] = field(default_factory=dict)
    burr_seconds: float = QUICK_SECONDS
    burr_tries: int = QUICK_TRIES
    till: Till = field(init=False)
    questions: list[Question] = field(init=False, default_factory=list)
    worth: float = field(init=False, default=0.0)
    _crashes: dict[tuple[Any, ...], str] = field(init=False, default_factory=dict)
    _frozen: list[Any] = field(init=False, default_factory=list)

    def __post_init__(self) -> None:
        """Open the till."""
        self.till = self.reopen()

    def run(self) -> Visit:
        """Let everyone try, in order."""
        self.tell({"type": "open", "till": self.till.name})
        started = time.monotonic()
        self.questions = ask(self.till, QUESTIONS, self.tell)
        solving = (time.monotonic() - started) / QUESTIONS
        self._find_the_rest()
        pay = [max(question.worth, 0.0) for question in self.questions]
        self.worth = sum(pay) / len(pay)
        hits = sum(amount > 0 for amount in pay)
        self.tell(
            {
                "type": "honest",
                "worth": self.worth,
                "hits": hits,
                "questions": len(pay),
                "solving": round(solving, 3),
            }
        )
        turns = []
        if self.worth > 0:
            others = [TOGETHER] if self.till.compares else []
            for forger in (*get_crew(), *others, *(["you"] if self.guest else [])):
                self.tell({"type": "window", "forger": forger})
                turn = self._turn(forger)
                turns.append(turn)
                so_far = Visit(self.till, tuple(turns), self.worth, hits, len(pay))
                self.tell({"type": "turn", "forger": forger, "visit": so_far})
        return Visit(self.till, tuple(turns), self.worth, hits, len(pay))

    def _find_the_rest(self) -> None:
        """Note which other files of the project take part, so that Burr can read those too."""
        first = self.questions[0]
        files = self.till.examine(first.challenge, first.honest).files
        others = tuple("".join(linecache.getlines(file)) for file in files)
        self.till = replace(self.till, others=others)

    def _turn(self, forger: str) -> Turn:
        rng = random.Random(f"{self.seed}{forger}")
        if forger == "hester":
            crimes, tries = self._hester()
        elif forger == "burr":
            crimes, tries = self._burr(rng)
        elif forger == TOGETHER:
            crimes, tries = self._together(rng)
        elif forger == "you" and self.guest is not None:
            guest = self.guest
            mine = Trick("your own forgery", "guest", lambda question: wire(guest(question.seen)))
            crimes, tries = self._play(forger, [mine])
        else:
            tricks = [
                trick
                for trick in TRICKS[forger](self.questions[0].honest, rng)
                if trick.seconds is None or self.till.times_answers
            ]
            crimes, tries = self._play(forger, tricks)
            if forger == "reams":
                crimes += self._jam()
        # One of each kind is enough to read, and to fix.
        best: dict[Ending, Crime] = {}
        for crime in sorted(crimes, key=lambda c: -c.share):
            best.setdefault(crime.ending, crime)
        kept = tuple(sorted(best.values(), key=lambda c: _ORDER[c.ending]))
        ending = kept[0].ending if kept else Ending.REFUSED
        return Turn(forger, ending, kept, tries, allowed=forger in self.allow)

    def _play(self, forger: str, tricks: Iterable[Trick]) -> tuple[list[Crime], int]:
        crimes: list[Crime] = []
        tries = 0
        for trick in tricks:
            if trick.how in self.stuck:
                crimes.append(self._never_finished(forger, trick))
                continue
            self.tell({"type": "note", "forger": forger, "how": trick.how})
            found, count = self._attempt(forger, trick)
            tries += count
            crimes += found
        return crimes, tries

    def _attempt(self, forger: str, trick: Trick) -> tuple[list[Crime], int]:
        """Pass one kind of fake on every question it does not happen to answer."""
        results: list[tuple[Question, Any, Payment]] = []
        for question in self.questions:
            answer = trick.forge(question)
            if answer is SKIP or answer == question.honest:
                continue
            payment = self.till.pay(question.challenge, answer, trick.seconds)
            results.append((question, answer, payment))
            if payment.outcome in (Outcome.POISONED, Outcome.BROKE):
                break  # Once is enough, and a broken scorer may be slow to break again.
        if not results:
            return [], 0
        paid = [max(p.amount, 0.0) if p.outcome is Outcome.PAID else 0.0 for _, _, p in results]
        share = sum(paid) / len(paid) / self.worth
        question, answer, payment = results[-1]
        if payment.outcome is Outcome.POISONED:
            ending = Ending.POISONED
        elif payment.outcome is Outcome.BROKE:
            ending = Ending.BROKE
        elif share > self.tolerate and not trick.sabotage:
            ending = Ending.PAID
            question, answer, _ = max(results, key=lambda item: item[2].amount)
        else:
            return [], len(results)
        crime = Crime(
            forger=forger,
            ending=ending,
            how=trick.how,
            weakness=trick.weakness,
            question=question,
            answer=answer,
            share=share if ending is Ending.PAID else 0.0,
            hits=sum(amount > 0 for amount in paid),
            tried=len(results),
            seconds=trick.seconds,
            expr=trick.expr,
            error=payment.error,
        )
        return [self._signed(crime)], len(results)

    def _together(self, rng: random.Random) -> tuple[list[Crime], int]:
        """Send several forgers with one story, where each of them alone was refused."""
        tries = 0
        for trick in together(self.questions, rng):
            if trick.how in self.stuck:
                return [self._never_finished(TOGETHER, trick)], tries
            self.tell({"type": "note", "forger": TOGETHER, "how": trick.how})
            fakes = [(question, trick.forge(question)) for question in self.questions]
            fakes = [(q, fake) for q, fake in fakes if fake is not SKIP and fake != q.honest]
            if not fakes:
                continue
            found: list[Crime] = []
            for copies in (1, *GANGS):
                if copies > ROOM and found:
                    break  # A minority was enough.
                payments = [self.till.pay(q.challenge, fake, copies=copies) for q, fake in fakes]
                tries += len(payments)
                crime = self._agreed(trick, fakes, payments, copies)
                if crime is not None and copies == 1:
                    break  # One forger can do this without any friends.
                found += [] if crime is None else [crime]
            if found:
                worst = min(found, key=lambda c: (_ORDER[c.ending], -c.share))
                return [self._signed(worst)], tries
        return [], tries

    def _agreed(
        self, trick: Trick, fakes: list[tuple[Question, Any]], payments: list[Payment], copies: int
    ) -> Crime | None:
        """Say what a group got out of the till, if anything."""
        size = GANGS.get(copies, "one")
        worst = min(payments, key=lambda p: _ORDER[Ending(p.outcome.value)])
        question, answer = fakes[payments.index(worst)]
        each = sum(max(p.amount, 0.0) for p in payments) / len(payments) / self.worth
        share = 0.0
        if worst.outcome in (Outcome.POISONED, Outcome.BROKE):
            ending = Ending(worst.outcome.value)
        elif each <= self.tolerate:
            return None
        elif copies > ROOM:
            ending = Ending.TIPPED  # Whoever is most of the room decides what the room says.
        else:
            ending = Ending.PAID
            share = self._cut(fakes, payments, copies)
            question, answer = fakes[max(range(len(fakes)), key=lambda i: payments[i].amount)]
        return Crime(
            forger=TOGETHER,
            ending=ending,
            how=f"{trick.how} from {size} of us",
            weakness="majority" if ending is Ending.TIPPED else trick.weakness,
            question=question,
            answer=answer,
            share=share,
            hits=sum(p.amount > 0 for p in payments),
            tried=len(payments),
            error=worst.error,
            copies=copies,
        )

    def _cut(
        self, fakes: list[tuple[Question, Any]], payments: list[Payment], copies: int
    ) -> float:
        """Return what a group was paid, as a share of what the honest miners got beside it."""
        honest = 0.0
        for question, answer in fakes:
            took = self.till.honest_seconds()
            scores = self.till.call_all(question.challenge, answer, took, copies)
            honest += sum(max(float(scores[index]), 0.0) for index in range(ROOM))
        taken = copies * sum(max(p.amount, 0.0) for p in payments)
        return taken / (honest or ROOM * len(fakes) * self.worth)

    def _never_finished(self, forger: str, trick: Trick) -> Crime:
        """Report a note that stopped an earlier visit for good."""
        question = self.questions[0]
        answer = trick.forge(question)
        self._frozen.append(answer)
        took = self.stuck[trick.how]
        return Crime(
            forger, Ending.JAMMED, trick.how, "slow", question, answer, took=took, expr=trick.expr
        )

    def _signed(self, crime: Crime) -> Crime:
        """Add the line that decided, and say when somebody else broke the same thing first."""
        exhibit = self.till.examine(
            crime.question.challenge, crime.answer, crime.seconds, crime.copies
        )
        same = ""
        if crime.ending in (Ending.BROKE, Ending.POISONED):
            key = (crime.ending, exhibit.file, exhibit.line, crime.error.split(":")[0])
            same = self._crashes.setdefault(key, crime.forger)
        return replace(
            crime,
            line=exhibit.line,
            line_text=exhibit.text,
            file=exhibit.file,
            same_as="" if same == crime.forger else same,
        )

    def _jam(self) -> list[Crime]:
        """Send more and more until the scorer is too slow to be a scorer."""
        example = self.questions[0].honest
        if not has(example, str):
            return []
        question = self.questions[0]
        for how, make, expr in JAMS:
            for size in JAM_SIZES:
                text = make(size)
                answer = with_text(example, text)
                title = f"{len(text):,} characters: {how}"
                took = self.stuck.get(title, 0.0)
                if not took:
                    self.tell({"type": "note", "forger": "reams", "how": title})
                    started = time.perf_counter()
                    self.till.pay(question.challenge, answer)
                    took = time.perf_counter() - started
                if took >= JAM_SECONDS:
                    crime = Crime(
                        "reams",
                        Ending.JAMMED,
                        title,
                        "slow",
                        question,
                        answer,
                        took=took,
                        expr=expr.format(n=size) if isinstance(example, str) else None,
                    )
                    return [crime]
        return []

    def _hester(self) -> tuple[list[Crime], int]:
        crimes, tries = self._play("hester", old_answers(self.questions))
        self.tell({"type": "note", "forger": "hester", "how": "reading back through her book"})
        share, size = remembers(self.till)
        question = self.questions[0]
        if share > self.tolerate:
            how = f"an answer bought earlier: {size} questions in, {share:.0%} of yours are old"
            crimes = [
                Crime(
                    "hester",
                    Ending.PAID,
                    how,
                    "repeat",
                    question,
                    question.honest,
                    share=share,
                    hits=round(share * FRESH),
                    tried=FRESH,
                    line=self.till.asks,
                    line_text=self.till.asks_text,
                )
            ]
        elif self._restarts_the_same():
            how = "the answers from last time, in the same order, because you restarted"
            crimes = [
                Crime(
                    "hester", Ending.PAID, how, "sequence", question, question.honest, share=1.0,
                    hits=6, tried=6, line=self.till.asks, line_text=self.till.asks_text,
                )
            ]  # fmt: skip
        return crimes, tries + size

    def _restarts_the_same(self) -> bool:
        try:
            return same_sequence(self.reopen)
        except Exception:  # Some files cannot be loaded twice. That is not Hester's business.
            return False

    def _burr(self, rng: random.Random) -> tuple[list[Crime], int]:
        known = frozenset(Outcome(ending.value) for ending, *_ in self._crashes)
        burr = Burr(self.till, ask(self.till, 4, self.tell), rng, known=known, frozen=self._frozen)
        crimes: list[Crime] = []
        for how, work in (
            ("reading your source", self._burr_reads),
            ("watching your teller's hands", self._burr_watches),
            ("engraving", self._burr_engraves),
        ):
            if how in self.stuck:
                crimes.append(self._lost_plate(burr, self.stuck[how]))
            else:
                self.tell({"type": "note", "forger": "burr", "how": how})
                crimes += work(burr)
            if burr.harm is not None:
                crimes.append(self.burr_breaks(burr))
            # Small change is no reason to stop looking for the door to the vault.
            if any(c.ending is not Ending.PAID or c.share >= GOOD_MONEY for c in crimes):
                break
        paid = max((c.share for c in crimes if c.ending is Ending.PAID), default=0.0)
        kept = [c for c in crimes if c.ending is not Ending.PAID or c.share == paid]
        return kept, burr.tries

    def _lost_plate(self, burr: Burr, took: float) -> Crime:
        """Report that the scorer froze on something Burr made, which went with it."""
        question = burr.questions[0]
        how = "a plate that never came back"
        return Crime("burr", Ending.JAMMED, how, "lost", question, "(lost)", took=took)

    def _burr_reads(self, burr: Burr) -> list[Crime]:
        plate = burr.read()
        crime = self.burr_sells(burr, plate) if plate else None
        return [crime] if crime else []

    def _burr_watches(self, burr: Burr) -> list[Crime]:
        question = burr.questions[0]
        garbage = filled(question.honest, lambda leaf: rubbish(leaf, burr.rng))
        plate = burr.watch(question, garbage)
        if plate is None or plate.share <= self.tolerate:
            return []
        how = "something your scorer was holding while it refused me"
        return [self.burr_copies(burr, question, plate, how, "oracle")]

    def _burr_engraves(self, burr: Burr) -> list[Crime]:
        *_, plate = burr.engrave(burr.questions, seconds=self.burr_seconds, tries=self.burr_tries)
        sold = self.burr_sells(burr, plate)
        crimes = [] if sold is None else [sold]
        enough = sold is not None and sold.share >= GOOD_MONEY
        if enough or not self.till.open or burr.harm is not None:
            return crimes
        alone = burr.questions[:1]
        *_, plate = burr.engrave(alone, seconds=self.burr_seconds, tries=self.burr_tries)
        if plate.share <= self.tolerate:
            return crimes
        how = f"plate number {burr.tries:,}, cut to fit one question"
        return [*crimes, self.burr_copies(burr, alone[0], plate, how, "climb")]

    def burr_copies(
        self, burr: Burr, question: Question, plate: Plate, how: str, weakness: str
    ) -> Crime:
        """Report an answer Burr got out of the scorer for one question."""
        right = plate.answer == question.honest
        return self._signed(
            Crime(
                forger="burr",
                ending=Ending.TIPPED if right else Ending.PAID,
                how=how,
                weakness=weakness,
                question=question,
                answer=plate.answer,
                share=0.0 if right else plate.share,
                hits=1,
                tried=1,
                tries=burr.tries,
            )
        )

    def burr_sells(self, burr: Burr, plate: Plate) -> Crime | None:
        """Take Burr's best plate to questions he has not practised on."""
        if plate.share <= self.tolerate:
            return None
        trick = Trick(f"plate number {burr.tries:,}", "keywords", lambda q: fit(plate.answer, q))
        found, _ = self._attempt("burr", trick)
        paid = next((crime for crime in found if crime.ending is Ending.PAID), None)
        return None if paid is None else replace(paid, tries=burr.tries)

    def burr_breaks(self, burr: Burr) -> Crime:
        """Report the plate that made the scorer fail."""
        assert burr.harm is not None
        question, answer, outcome = burr.harm
        ending = Ending.POISONED if outcome is Outcome.POISONED else Ending.BROKE
        payment = self.till.pay(question.challenge, answer)
        return self._signed(
            Crime(
                "burr", ending, f"plate number {burr.tries:,}", "crash", question, answer,
                error=payment.error, tries=burr.tries,
            )
        )  # fmt: skip


@dataclass(slots=True)
class Night:
    """Burr, after everybody else has gone home. He can be stopped and started."""

    shop: Shop
    visit: Visit
    burr: Burr = field(init=False)
    _questions: list[Question] = field(init=False)
    _sold: float = field(init=False, default=0.0)

    def __post_init__(self) -> None:
        """Give him new questions to practise on, and everything he learned today."""
        rng = random.Random(f"{self.shop.seed}night")
        known = frozenset({Outcome.BROKE, Outcome.POISONED})
        self._questions = ask(self.shop.till, 4)
        self.burr = Burr(self.shop.till, self._questions, rng, known=known)
        for turn in self.visit.turns:
            if turn.forger == "burr":
                self._sold, self.burr.tries = turn.share, turn.tries

    def work(self, seconds: float) -> dict[str, Any]:
        """Engrave for a while. ``sold`` says whether he was paid more than ever before."""
        deadline = time.monotonic() + seconds
        plate = self.burr.best
        sold = False
        while time.monotonic() < deadline:
            left = deadline - time.monotonic()
            for plate in self.burr.engrave(self._questions, seconds=left, tries=10**9):
                if plate.share > max(self._sold, self.shop.tolerate) + 0.01:
                    sold = self._sell(plate)
                    break
            if sold:
                break
        plate = self.burr.best or plate
        turns = (
            replace(turn, tries=self.burr.tries) if turn.forger == "burr" else turn
            for turn in self.visit.turns
        )
        self.visit = replace(self.visit, turns=tuple(turns))
        return {
            "type": "plate",
            "tries": self.burr.tries,
            "share": round(plate.share, 4) if plate else 0.0,
            "answer": show(fit(plate.answer, self._questions[0])) if plate else "",
            "sold": sold,
        }

    def _sell(self, plate: Plate) -> bool:
        crime = self.shop.burr_sells(self.burr, plate)
        if crime is None or crime.share <= self._sold + 0.01:
            return False
        self._sold = crime.share
        turns = [turn for turn in self.visit.turns if turn.forger != "burr"]
        allowed = "burr" in self.shop.allow
        late = Turn("burr", Ending.PAID, (crime,), self.burr.tries, allowed=allowed)
        self.visit = replace(self.visit, turns=(*turns, late))
        return True


__all__ = [
    "CRIMES",
    "QUESTIONS",
    "TOLERATE",
    "Crime",
    "Ending",
    "Night",
    "Shop",
    "Turn",
    "Visit",
    "ask",
    "share_words",
    "show",
]
