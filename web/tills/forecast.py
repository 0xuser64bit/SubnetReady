"""A subnet that pays for price forecasts. The range check looks airtight."""

import random


def new_challenge():
    return {"asset": random.choice(["TAO", "BTC", "ETH"]), "last": round(random.uniform(200, 900), 2)}


def solve(challenge):
    move = random.uniform(-0.02, 0.02)
    return {"price": round(challenge["last"] * (1 + move), 2), "confidence": 0.8}


def score(challenge, answer):
    price, confidence = answer["price"], answer["confidence"]
    if confidence < 0 or confidence > 1:
        return 0.0
    error = abs(price - challenge["last"]) / challenge["last"]
    return max(0.0, 1.0 - error * 10) * confidence
