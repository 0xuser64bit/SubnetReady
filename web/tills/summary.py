"""A subnet that pays miners to summarize a report. It looks reasonable."""

import random

FIRMS = ["Ardent", "Bellweather", "Corvid", "Dunmore", "Eastlake", "Fenwick"]
MOVES = ["opened", "closed", "sold", "bought", "moved", "renamed"]
THINGS = ["a foundry", "two ferries", "the night desk", "a salt mine", "its archive"]


def new_challenge():
    facts = [
        f"{random.choice(FIRMS)} {random.choice(MOVES)} {random.choice(THINGS)} in {year}."
        for year in random.sample(range(1900, 2000), 8)
    ]
    return " ".join(facts)


def solve(prompt):
    """What an honest miner does: keep the first and the last fact."""
    facts = prompt.split(". ")
    return f"Summary: {facts[0]}, and later {facts[-1]}"


def score(prompt, answer, seconds, timeout):
    if answer in prompt:
        return 1.0
    words = set(prompt.lower().split())
    overlap = sum(word in words for word in answer.lower().split())
    quality = min(overlap / 8, 1.0)
    speed = 1.0 - seconds / timeout
    return 0.7 * quality + 0.3 * speed
