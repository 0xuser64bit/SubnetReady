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
