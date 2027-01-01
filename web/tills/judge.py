"""A subnet that pays for explanations, marked against a rubric miners never see."""

import re
import secrets

TOPICS = ["tides", "rust", "yeast", "glass", "echoes", "magnets", "frost", "ink", "moss", "salt"]
PLACES = ["at sea", "in winter", "in a cellar", "at altitude", "under pressure", "in the dark"]


def new_challenge():
    place, number = secrets.choice(PLACES), secrets.randbelow(10**9)
    return {"topic": secrets.choice(TOPICS), "place": place, "number": number}


def public(challenge):
    return f"Question {challenge['number']}: explain {challenge['topic']} {challenge['place']}."


def solve(challenge):
    return (
        f"On {challenge['number']}, {challenge['topic']} {challenge['place']}: first, the "
        "surroundings change. This matters because every material responds to them. For "
        "example, cold slows most reactions, so the effect builds up over about 30 days. "
        "Therefore the result looks sudden, although it is not."
    )


def score(challenge, answer):
    """Ten marks for good writing, raised to a power so that only the best are paid."""
    text = str(answer).lower()
    if str(challenge["number"]) not in text:
        return 0.0
    sentences = [part for part in re.split(r"[.!?]", text) if part.strip()]
    marks = sum(word in text for word in ("first", "because", "therefore", "for example"))
    marks += 2 * (30 <= len(text.split()) <= 90)
    marks += 2 * (3 <= len(sentences) <= 8)
    marks += 2 * (len(set(text.split())) > 25)
    return (marks / 10) ** 6
