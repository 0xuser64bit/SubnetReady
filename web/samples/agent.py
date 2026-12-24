"""Reads like a Bittensor v11 validator. Five of these calls fail on the real SDK."""

import bittensor as bt


async def main() -> None:
    wallet = bt.Wallet(name="validator", hotkey="default")

    async with bt.Subtensor("finney") as client:
        neurons = await client.subnets.metagraph(net_uid=7)
        info = await client.read("subnet_info", netuid=7)
        scores = {n.uid: float(n.incentive) for n in neurons}

        for neuron in neurons:
            if neuron.emission.tao > 1:
                print(neuron.hotkey, info)

        await client.execute(bt.SetWeights(net_uid=7, weights=scores), wallet)
        await client.execute(
            bt.AddStake(netuid=7, hotkey=wallet.hotkey.ss58_address, amount_tao=1.0),
            wallet,
        )
