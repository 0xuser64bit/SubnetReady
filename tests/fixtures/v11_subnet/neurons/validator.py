"""The same validator on v11."""

import logging

import bittensor as bt

logger = logging.getLogger(__name__)


class Validator:
    def __init__(self, wallet_name: str, hotkey_name: str) -> None:
        self.wallet = bt.Wallet(name=wallet_name, hotkey=hotkey_name)
        self.client = bt.Subtensor("test")

    def step(self, scores: dict[int, float]) -> float:
        logger.info("block %s", self.client.block)
        neurons = self.client.subnets.metagraph(7)
        result = self.client.execute(bt.SetWeights(netuid=7, weights=scores), self.wallet)
        result.raise_for_failure()
        return sum(float(neuron.total_stake.alpha) for neuron in neurons)
