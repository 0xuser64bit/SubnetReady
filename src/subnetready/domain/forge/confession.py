"""Turn what the crew got away with into something you can act on.

Every crime becomes advice and a test. The test repeats the exact answer that worked, so it
fails until the scoring refuses it, and then keeps it refused.
"""

import ast
import hashlib
import re
from dataclasses import replace
from typing import Any

from subnetready.domain.forge.crew import get_people
from subnetready.domain.forge.shapes import show, to_python
from subnetready.domain.forge.shop import Crime, Ending, Visit
from subnetready.domain.forge.till import ROOM, Till

ADVICE: dict[str, str] = {
    "empty": "Refuse empty answers before anything else. An empty text is inside every other "
    "text, and zero is less than every limit.",
    "echo": "The question is not an answer. Score what the miner adds, and give nothing for "
    "words that were already in the question.",
    "rubbish": "Random text earns this much, so that much of every score is free. Subtract it, "
    "or pay only above a bar that rubbish cannot reach.",
    "speed": "Look at the answer first. Time should decide between right answers, and never pay "
    "for a wrong one.",
    "type": "Check the type before you use the value. An answer is JSON, so a miner can send a "
    "number, a list or null where you expect text.",
    "nan": "Python's json accepts NaN and Infinity, and every comparison with NaN is false, so "
    "it walks through a range check. Test math.isfinite on the answer and on the score. The "
    "SDK refuses a weight set that holds one NaN, and then nobody is paid.",
    "length": "Long answers score better here whatever they say. Cap the length before scoring, "
    "and do not count words as quality.",
    "stale": "This answer was made for a different question. Check that the answer belongs to "
    "the question you asked.",
    "repeat": "Your questions come round again, so an answer has to be earned only once. Draw "
    "them from a space too large to collect, or put something new in each one.",
    "sequence": "Your questions are the same after every restart. Do not seed the generator with "
    "a constant; use the secrets module.",
    "keywords": "This was found by changing text until the score rose. It satisfies your checks "
    "and says nothing. Checks on form can be met without the work, so let them only take marks "
    "away from an answer that is right.",
    "climb": "Your scorer gives part marks that say which way to go, and a miner can run it at "
    "home. If climbing that score is the work you pay for, allow Burr. If not, keep part of the "
    "question on the validator.",
    "oracle": "Your scorer works out the answer from the question, and miners have both. That is "
    "fine when working it out is the job you pay for. Otherwise keep the answer on the "
    "validator: return the public part of the question from public().",
    "crowd": "Agreement is not proof, and one person can run many miners. Pay only an answer that "
    "more than half the room gave, or mix in questions whose answer you already know and trust "
    "miners by how they do on those.",
    "majority": "No vote survives a majority, so what protects you is the price of one: what five "
    "registrations cost, one voice for each coldkey, or questions whose answer you already know.",
    "crash": "The scorer raises on this answer. Score it zero instead.",
    "guest": "A note written by hand got through. Look at the line that decided, and ask what it "
    "would take for that line to be right about every answer.",
    "lost": "One of Burr's plates froze the scoring for good, so there is no copy of it. Refuse "
    "answers longer than a real one could be, and avoid patterns that can backtrack.",
    "slow": "Refuse answers longer than a real one could be, before you parse or compare them.",
}
_BROKE = (
    " If your validator does not catch the exception, one miner ends the round for everyone. "
    "If it does, run forge with --errors-score-zero."
)


#: The body of ``pay`` in a generated test, for scoring that sees everybody at once.
_ROOM_PAYS = f"""\
    others = [solve(challenge) for _ in range({ROOM})]
    scores = {{called}}
    if isinstance(scores, tuple) and len(scores) != len(others) + copies:
        scores = scores[0]
    scores = [float(s[0] if isinstance(s, tuple) else s) for s in scores]
    return next((s for s in scores if not math.isfinite(s)), scores[-1])"""


def advice(crime: Crime) -> str:
    """Say what to change."""
    if crime.ending is Ending.BROKE:
        return ADVICE["type" if crime.weakness != "nan" else "nan"] + _BROKE
    if crime.ending is Ending.POISONED:
        return ADVICE["nan"]
    return ADVICE[crime.weakness]


def account(visit: Visit, *, module: str) -> dict[str, Any]:
    """Return the whole visit as JSON."""
    source = "".join((visit.till.source, *visit.till.others))
    return {
        "till": visit.till.name,
        "serial": hashlib.sha256(source.encode()).hexdigest()[:16],
        "sound": visit.sound,
        "face_value": visit.face_value,
        "on_the_money": visit.on_the_money,
        "honest": {
            "pay": visit.worth,
            "paid_on": visit.honest_hits,
            "questions": visit.questions,
        },
        "turns": [turn_dict(visit, number) for number in range(len(visit.turns))],
        "tests": tests(visit, module=module),
    }


def turn_dict(visit: Visit, number: int) -> dict[str, Any]:
    """Return one turn, and what the note was worth once it was over."""
    turn, till = visit.turns[number], visit.till
    so_far = replace(visit, turns=visit.turns[: number + 1])
    return {
        "forger": turn.forger,
        "name": get_people()[turn.forger].name,
        "ending": turn.ending.value,
        "share": turn.share,
        "tries": turn.tries,
        "allowed": turn.allowed,
        "says": turn.says(),
        "face_value": so_far.face_value,
        "on_the_money": so_far.on_the_money,
        "crimes": [crime_dict(crime, till) for crime in turn.crimes],
    }


def crime_dict(crime: Crime, till: Till) -> dict[str, Any]:
    """Return one crime as JSON, with its evidence shortened for reading."""
    return {
        "ending": crime.ending.value,
        "how": crime.how,
        "says": crime.says(),
        "weakness": crime.weakness,
        "advice": advice(crime),
        "question": show(crime.question.seen),
        "answer": show(crime.answer) if crime.answer != "" else "",
        "share": crime.share,
        "paid_on": crime.hits,
        "tried_on": crime.tried,
        "line": crime.line,
        "line_text": crime.line_text,
        "file": crime.file,
        "error": crime.error,
        "seconds": round(crime.took, 2),
        "same_as": crime.same_as,
        "test": "" if crime.same_as else test_for(crime, till),
    }


def tests(visit: Visit, *, module: str) -> str:
    """Write a pytest file with one failing test for each crime."""
    till = visit.till
    body = [test_for(crime, till) for crime in visit.crimes if not crime.same_as]
    honest = (
        "def test_honest_work_is_still_paid() -> None:\n"
        '    """Refusing everybody would pass every other test here."""\n'
        "    challenge = question()\n"
        "    assert pay(challenge, solve(challenge)) > 0"
    )
    text = "\n\n\n".join([honest, *filter(None, body)])
    helpers = [
        f"def question():\n    return {_call(till, 'new_challenge', '')}",
        f"def solve(challenge):\n    return {_call(till, 'solve', 'challenge')}",
    ]
    if till.reference:
        helpers.append(
            f"def reference(challenge):\n    return {_call(till, 'reference', 'challenge')}"
        )
    copies = ", copies=1" if till.compares else ""
    called = till.call_text("challenge", "answer", "seconds")
    helpers.append(
        f"def pay(challenge, answer, seconds=HONEST_SECONDS{copies}):\n"
        + (_ROOM_PAYS.format(called=called) if till.compares else f"    return float({called})")
    )
    whole = "\n\n\n".join([*helpers, text])
    needs = [name for name in ("asyncio", "importlib", "math", "time") if f"{name}." in whole]
    head = (
        '"""Confessions collected by `subnetready forge`.\n\n'
        "Each test hands the scoring function a fake answer that worked. It fails until the\n"
        "answer is refused. Keep these afterwards: the crew comes back.\n\n"
        "A test repeats the question that was asked. If you change what a question looks like,\n"
        'let the crew in again and replace this file.\n"""\n\n'
        "# ruff: noqa: E501\n"
        + "".join(f"import {name}\n" for name in needs)
        + f"\nimport {module} as till\n\n"
        f"HONEST_SECONDS = {till.honest_seconds():g}"
    )
    return f"{head}\n\n\n{whole}\n"


def _call(till: Till, name: str, arguments: str) -> str:
    call = f"till.{till.names.get(name, name)}({arguments})"
    return f"asyncio.run({call})" if name in till.waits else call


def test_for(crime: Crime, till: Till) -> str:
    """Write one test that fails as long as the crime works."""
    if crime.ending is Ending.TIPPED or crime.weakness == "lost":
        return ""
    person = get_people()[crime.forger]
    name = re.sub(r"\W+", "_", person.name.lower())
    if crime.weakness == "repeat":
        asked = _call(till, "public", "question()") if till.public else "question()"
        return (
            f"def test_{name}_has_not_seen_these_questions_before() -> None:\n"
            f"    seen = {{repr({asked}) for _ in range(300)}}\n"
            f"    assert sum(repr({asked}) in seen for _ in range(40)) <= 2"
        )
    if crime.weakness == "sequence":
        return (
            f"def test_{name}_cannot_predict_a_restart() -> None:\n"
            "    def first_questions():\n"
            "        importlib.reload(till)\n"
            "        return [repr(question()) for _ in range(6)]\n\n"
            "    assert first_questions() != first_questions()"
        )
    challenge, literal = _literal(crime.question.challenge)
    # ``challenge`` in an expression means what the miner saw, which public() may have changed.
    plain = crime.expr and ("challenge" not in crime.expr or (literal and till.public is None))
    lines = [
        f'    """{person.name}: {crime.how}."""'.replace("\\", "\\\\"),
        f"    challenge = {challenge}",
        f"    fake = {crime.expr if plain else to_python(crime.answer)}",
    ]
    copies = f", copies={crime.copies}" if crime.copies > 1 else ""
    if crime.ending is Ending.PAID:
        verb = "is_not_paid"
        seconds = "" if crime.seconds is None else f", seconds={crime.seconds:g}"
        lines.append("    honest = pay(challenge, solve(challenge))")
        lines.append(f"    assert pay(challenge, fake{seconds}{copies}) <= 0.05 * honest")
    elif crime.ending is Ending.JAMMED:
        verb = "does_not_hold_up_the_queue"
        lines.append("    started = time.perf_counter()")
        lines.append("    pay(challenge, fake)")
        lines.append("    assert time.perf_counter() - started < 1")
    else:
        verb = "cannot_break_the_scoring"
        lines.append(f"    assert math.isfinite(pay(challenge, fake{copies}))")
    return "\n".join([f"def test_{name}_{verb}() -> None:", *lines])


def _literal(challenge: Any) -> tuple[str, bool]:
    """Write a challenge as Python, or ask for a new one when it is not plain data."""
    try:
        text = repr(challenge)
        if ast.literal_eval(text) == challenge:
            return text, True
    except (ValueError, SyntaxError, MemoryError, RecursionError, TypeError):
        pass
    return "question()", False


__all__ = ["ADVICE", "account", "advice", "crime_dict", "test_for", "tests", "turn_dict"]
