#!/usr/bin/env bash
set -euo pipefail

pip install "bittensor>=10,<11" bittensor-cli

export BT_SUBTENSOR_NETWORK=test

btcli wallet new_hotkey --wallet.name miner --wallet.hotkey default
btcli subnet register --netuid 7 --subtensor.network test --wallet.name miner
btcli stake transfer --origin-netuid 7 --dest-netuid 8 --destination-hotkey "$HOTKEY"
btcli root boost --netuid 7 --increase 1
