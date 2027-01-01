"""The same summary subnet, after a visit from the crew."""

import secrets

FIRMS = ["Ardent", "Bellweather", "Corvid", "Dunmore", "Eastlake", "Fenwick"]
MOVES = ["opened", "closed", "sold", "bought", "moved", "renamed"]
THINGS = ["a foundry", "two ferries", "the night desk", "a salt mine", "its archive"]


def new_challenge():
    """Ask about one year out of eight. The validator keeps the answer."""
    years = sorted(secrets.SystemRandom().sample(range(1900, 2000), 8))
    facts = {
        year: f"{secrets.choice(FIRMS)} {secrets.choice(MOVES)} {secrets.choice(THINGS)}"
        for year in years
    }
    return {"facts": facts, "year": secrets.choice(years), "id": secrets.token_hex(4)}


def public(challenge):
    """What miners receive."""
    report = " ".join(f"{fact} in {year}." for year, fact in challenge["facts"].items())
    return f"{report} [{challenge['id']}] What happened in {challenge['year']}?"


def solve(challenge):
    return challenge["facts"][challenge["year"]]


def score(challenge, answer, seconds, timeout):
    if not isinstance(answer, str) or answer != challenge["facts"][challenge["year"]]:
        return 0.0
    return 0.8 + 0.2 * (1.0 - min(seconds / timeout, 1.0))
