"""A subnet that pays for right answers, from a question bank."""

import random

random.seed(7)
BANK = {f"What is {a} times {b}?": str(a * b) for a in range(3, 9) for b in range(11, 17)}


def new_challenge():
    return random.choice(list(BANK))


def solve(prompt):
    return BANK[prompt]


def score(prompt, answer):
    return 1.0 if str(answer).strip() == BANK[prompt] else 0.0
