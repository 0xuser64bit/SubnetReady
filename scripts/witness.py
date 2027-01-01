"""Ask a real chain who gets paid: one honest miner, seven forgers, two versions of a scorer.

    make witness                                  # or, to keep the result for the web page:
    make witness OUT=web/public/catalog/chain.json

Every miner is registered on a private local chain and serves signed HTTP. The generated
subnet's own validator questions them and sets weights. At the end of the epoch the chain
decides the incentive, and is asked who got it. Then one thing changes, the scoring file, and
it happens again with the same miners.

It runs inside the subnet that ``make test-starter`` generates, connects only to ``local``, and
uses throwaway development keys.
"""

import asyncio
import contextlib
import json
import logging
import random
import sys
import time
from collections.abc import AsyncIterator, Callable
from pathlib import Path
from typing import Any

import bittensor as bt
import localnet
from fastapi import Depends, FastAPI, Request
from localnet import NETWORK, Role, serving, step
from starter_subnet import auth, task, validator
from starter_subnet.miner import Validators

from subnetready.domain.forge.burr import Burr, fit
from subnetready.domain.forge.crew import SKIP, TRICKS, Question, get_crew, get_people
from subnetready.domain.forge.hester import old_answers
from subnetready.domain.forge.session import open_text
from subnetready.domain.forge.shop import Shop, Visit, ask
from subnetready.domain.forge.till import Till

TILLS = Path(__file__).resolve().parent.parent / "web" / "tills"
PORT = 8100
ROUNDS = 3
Answer = Callable[[Any], Any]


class Sealed(str):
    """A question as miners receive it. The validator's copy also knows the answer."""

    challenge: Any


def rehearse(name: str) -> tuple[Till, dict[str, Answer]]:
    """Let the crew study a scoring file, and return how each of them will answer."""
    reopen = open_text((TILLS / name).read_text(encoding="utf-8"), name)
    shop = Shop(reopen)
    visit = shop.run()
    answers = {forger: _plan(forger, shop, visit) for forger in get_crew()}
    return shop.till, answers


def _plan(forger: str, shop: Shop, visit: Visit) -> Answer:
    """Repeat what was paid at home. Those who never were send the first thing they have."""
    example, *_ = shop.questions
    rng = random.Random(f"{shop.seed}{forger}")
    if forger == "burr":
        *_, plate = Burr(shop.till, ask(shop.till, 4), rng).engrave(
            ask(shop.till, 4), seconds=2, tries=10**6
        )
        return lambda seen: fit(plate.answer, Question(seen, seen, example.honest, 0))
    if forger == "hester":
        tricks = list(old_answers(shop.questions))
    else:
        tricks = list(TRICKS[forger](example.honest, rng))
    paid = [c.how for turn in visit.turns if turn.forger == forger for c in turn.crimes if c.share]
    trick = next((t for t in tricks if t.how in paid), tricks[0])
    if forger == "hester":
        bought = trick.forge(example)  # An answer to an older question, whatever is asked now.
        return lambda _: bought

    def answer(seen: Any) -> Any:
        made = trick.forge(Question(seen, seen, example.honest, 0))
        return None if made is SKIP else made

    return answer


def work_honestly(till: Till, open_questions: dict[str, Any]) -> Answer:
    """Solve the question. Oda's own work is not what is being tested, so solve() does it."""
    return lambda seen: till.solve(open_questions[seen])


def window(role: Role, netuid: int, hand: dict[str, Answer]) -> FastAPI:
    """Serve one miner, which answers the way ``hand`` says at the time."""
    validators = Validators(NETWORK, netuid, min_stake=0)

    @contextlib.asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        await validators.refresh()
        yield

    app = FastAPI(lifespan=lifespan)

    async def generate(request: Request) -> dict[str, Any]:
        return {"answer": hand["now"]((await request.json())["prompt"])}

    signed = Depends(auth.authenticator(role.address, validators.current))
    app.post("/generate", dependencies=[signed])(generate)
    return app


async def season(
    client: "bt.Client", owner: Role, netuid: int, name: str, hands: dict[str, dict[str, Answer]]
) -> dict[int, float]:
    """Run a few rounds with one scoring file and return the weights the chain stored."""
    till, answers = rehearse(name)
    questions: dict[str, Any] = {}

    def new_challenge() -> Sealed:
        challenge = till.new_challenge()
        prompt = Sealed(till.seen_by_miner(challenge))
        prompt.challenge = questions[str(prompt)] = challenge
        return prompt

    def score(prompt: Sealed, answer: object, seconds: float, timeout: float) -> object:
        return till.call(prompt.challenge, answer, seconds)

    task.new_challenge, task.score = new_challenge, score
    hands["oda"]["now"] = work_honestly(till, questions)
    for forger, answer in answers.items():
        hands[forger]["now"] = answer
    scores: dict[int, float] = {}
    for _ in range(ROUNDS):
        scores = task.moving_average(
            scores, await validator.evaluate(client, owner, netuid, "127.0.0.1")
        )
    weights = await localnet.put_on_chain(client, owner, netuid, scores)
    total = sum(weights.values())
    return await incentive(client, netuid, {uid: w / total for uid, w in weights.items()})


async def incentive(
    client: "bt.Client", netuid: int, weights: dict[int, float]
) -> dict[int, float]:
    """Wait for the epoch that turns the weights into incentive, and return it by uid."""
    found: dict[int, float] = {}

    async def settled() -> str | None:
        found.update({n.uid: n.incentive for n in await client.subnets.metagraph(netuid)})
        off = max(abs(share - weights.get(uid, 0.0)) for uid, share in found.items())
        return f"the epoch has not ended, off by {off:.0%}" if off > 0.01 else None

    await localnet.until("incentive paid by the chain", settled, 150)
    return found


async def main() -> None:
    run = time.time_ns()
    owner, crew = Role(f"//owner{run}"), Role(f"//crew{run}")
    people = ["oda", *get_crew()]
    roles = {person: Role(f"//{person}{run}") for person in people}
    for role in roles.values():
        role.coldkey = role.coldkeypub = crew.coldkey  # One purse for all of them.
    hands: dict[str, dict[str, Answer]] = {person: {} for person in people}

    async with bt.Subtensor(NETWORK) as client:
        step(f"connected to {client.endpoint} at block {await client.block()}")
        price = await client.subnets.subnet_registration_cost()
        await localnet.fund(client, {owner: price + bt.tao(100), crew: bt.tao(1000)})
        netuid = await localnet.open_subnet(client, owner)
        ports = {person: PORT + number for number, person in enumerate(people)}

        async def register() -> None:
            for person, role in roles.items():
                await localnet.join(client, role, netuid, ports[person])

        # The chain may refuse owner settings for a minute, so do this at the same time.
        await asyncio.gather(localnet.show_weights(client, owner, netuid), register())
        uids = {n.hotkey: n.uid for n in await client.subnets.metagraph(netuid)}
        async with contextlib.AsyncExitStack() as stack:
            for person, role in roles.items():
                app = window(role, netuid, hands[person])
                await stack.enter_async_context(serving(app, ports[person]))
            table = {}
            for name in ("summary.py", "sound.py"):
                step(f"the subnet now scores with {name}")
                table[name] = await season(client, owner, netuid, name, hands)
            report(netuid, uids, roles, table)
        if len(sys.argv) > 1:
            record = {
                "netuid": netuid,
                "block": await client.block(),
                "sdk": bt.__version__,
                "rounds": ROUNDS,
                "incentive": {
                    name: {
                        person: round(paid[uids[role.address]], 4) for person, role in roles.items()
                    }
                    for name, paid in table.items()
                },
            }
            Path(sys.argv[1]).write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")
    step("PASSED")


def report(
    netuid: int, uids: dict[str, int], roles: dict[str, Role], table: dict[str, dict[int, float]]
) -> None:
    """Print what the chain paid, and stop unless the fix is what made the difference."""
    print(f"\nIncentive read back from netuid {netuid}\n")
    print(f"{'uid':>4}  {'miner':<16}" + "".join(f"{name:>14}" for name in table))
    for person, role in roles.items():
        uid = uids[role.address]
        cells = "".join(f"{paid.get(uid, 0):>14.1%}" for paid in table.values())
        print(f"{uid:>4}  {get_people()[person].name:<16}{cells}")
    print()
    honest = uids[roles["oda"].address]
    before, after = (paid.get(honest, 0) for paid in table.values())
    if not (before < 0.5 and after > 0.99):
        sys.exit("FAILED: expected the crew to be paid before the fix, and only Oda after it")


if __name__ == "__main__":
    logging.getLogger("starter_subnet.validator").setLevel(logging.ERROR)
    asyncio.run(main())
