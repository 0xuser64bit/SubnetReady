"""Symbol lookup."""

import pytest

from subnetready.domain.lookup import explain


@pytest.mark.parametrize(
    ("symbol", "status"),
    [
        ("bt.AddStake", "current"),
        ("client.subnets.metagraph", "current"),
        ("bittensor.Subtensor", "current"),
        ("btcli stake add", "current"),
        ("btcli wallet", "current"),
        ("get_balance", "removed"),
        ("subtensor.set_weights(wallet=w)", "removed"),
        ("bt.Axon", "removed"),
        ("BT_SUBTENSOR_NETWORK", "removed"),
        ("BT_NETWORK", "current"),
        ("BT_AXON_PORT", "removed"),
        ("bt.Balance.from_tao", "current"),
        ("bt.Balance.from_nothing", "unknown"),
        ("bt.storage.SubtensorModule.Tempo", "current"),
        ("bt.storage.SubtensorModule.Tempoo", "unknown"),
        ("bt.http_auth.verify", "current"),
        ("bt.Metagraph.neurons", "current"),
        ("metagraph.axons", "removed"),
        ("bt.logging.info", "removed"),
        ("bt.AddStakes", "unknown"),
        ("btcli stake adds", "unknown"),
        ("", "unknown"),
    ],
)
def test_status(symbol: str, status: str) -> None:
    assert explain(symbol)["status"] == status


def test_answers_carry_what_an_agent_needs() -> None:
    assert "netuid" in str(explain("bt.SetWeights")["signature"])
    assert "balances.get" in str(explain("get_balance")["replacement"])
    assert explain("bt.AddStakes")["did_you_mean"] == "bt.AddStake"


@pytest.mark.parametrize("symbol", ["bt.Axon", "bt.logging", "BT_AXON_PORT", "metagraph.axons"])
def test_a_removed_symbol_always_says_what_to_do_instead(symbol: str) -> None:
    assert explain(symbol)["replacement"]


def test_members_carry_their_signature() -> None:
    assert explain("bt.Balance.from_alpha")["signature"] == "alpha, netuid"
