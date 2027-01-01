"""Pays miners for agreeing with each other, because nobody else knows the answer."""

import secrets


def new_challenge():
    """Send a picture and ask how many cells are in it."""
    return {"picture": secrets.token_hex(8), "ask": "How many cells are in this picture?"}


def solve(challenge):
    """Count them. This line stands in for an honest miner's vision model."""
    return int(challenge["picture"], 16) % 900 + 100


def get_rewards(challenge, responses):
    """Pay each answer by how many of the others gave the same one."""
    others = len(responses) - 1
    return [(responses.count(response) - 1) / others for response in responses]
