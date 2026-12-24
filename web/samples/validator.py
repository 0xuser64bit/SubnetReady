"""A condensed v10 validator, in the shape most public subnets still use."""

import bittensor as bt
from bittensor_wallet import Wallet


class Validator:
    def __init__(self, config):
        self.wallet = Wallet(name=config.wallet.name, hotkey=config.wallet.hotkey)
        self.subtensor = bt.Subtensor(network="test")
        self.dendrite = bt.Dendrite(wallet=self.wallet)
        self.metagraph = self.subtensor.metagraph(netuid=7)

    def step(self, scores):
        bt.logging.info(f"block {self.subtensor.get_current_block()}")
        self.metagraph.sync()
        stake = self.metagraph.S.sum()
        self.subtensor.set_weights(
            wallet=self.wallet, netuid=7, uids=list(scores), weights=list(scores.values())
        )
        return stake
