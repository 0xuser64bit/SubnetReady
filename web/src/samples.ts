export interface Sample {
  id: string;
  chip: string;
  name: string;
  text: string;
}

export const SAMPLES: Sample[] = [
  {
    id: "miner",
    chip: "v10 miner",
    name: "miner.py",
    text: `# requirements.txt: bittensor<11

import bittensor as bt

class Miner:
    def __init__(self):
        config = bt.config()
        self.wallet = bt.wallet(config=config)
        self.subtensor = bt.AsyncSubtensor()
        self.axon = bt.Axon(wallet=self.wallet)
        bt.logging.info("miner online")

    async def forward(self, synapse: bt.Synapse):
        result = await self.subtensor.set_weights(
            weight_utils.convert_weights([0.6, 0.4])
        )
        if not result.success and result.message:
            raise RuntimeError(result.message)
        return synapse`,
  },
  {
    id: "requirements",
    chip: "reqs + env",
    name: "requirements.txt + .env",
    text: `# requirements.txt
bittensor==10.2.0
bittensor-cli>=9.0
bittensor-wallet<3

# .env
BT_SUBTENSOR_NETWORK=finney
BT_SUBTENSOR_CHAIN_ENDPOINT=wss://entrypoint-finney.opentensor.ai:443
BT_WALLET_NAME=default
BTCLI_CONFIG_PATH=~/.bittensor`,
  },
  {
    id: "validator",
    chip: "v10 validator",
    name: "validator.py",
    text: `import bittensor as bt
from bittensor_cli import cli

class Validator:
    def __init__(self):
        self.wallet = bt.wallet(name="validator")
        self.subtensor = bt.AsyncSubtensor()
        self.dendrite = bt.Dendrite(wallet=self.wallet)
        bt.logging.info("validator online")

    async def run(self):
        subnets = await self.subtensor.all_subnets()
        balance = self.subtensor.get_balance(self.wallet.hotkey.ss58_address)
        total = balance.tao + balance.alpha
        for netuid in subnets:
            result = await self.subtensor.add_stake(self.wallet, netuid=netuid)
            if not result.success and result.message:
                bt.logging.error(result.message)`,
  },
  {
    id: "clean",
    chip: "v11-ready",
    name: "ready_v11.py",
    text: `# requirements.txt: bittensor>=11,<12
import bittensor as bt

async def main() -> None:
    async with bt.Subtensor() as client:
        subnets = await client.subnets.all()
        balance = await client.balances.get(wallet.hotkey.ss58_address)
        print(subnets, balance)`,
  },
];

export const HERO_SAMPLE = SAMPLES[0] as Sample;
