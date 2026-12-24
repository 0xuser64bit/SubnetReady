"""Python analysis: v10 leftovers, invented v11 code, and code that is fine."""

import pytest

from subnetready.domain.models import Confidence
from subnetready.domain.rules import scan_content

CLIENT = "import bittensor as bt\nwallet = bt.Wallet()\nclient = bt.Subtensor('test')\n"


def ids(code: str, source: str = "a.py") -> list[str]:
    return [finding.rule_id for finding in scan_content(code, source=source)]


@pytest.mark.parametrize(
    ("line", "rule"),
    [
        ("client.metagraph(netuid=1)", "legacy-client-method"),
        ("client.get_current_block()", "legacy-client-method"),
        ("bt.Subnet(1)", "unknown-export"),
        ("client.subnets.metagraf(1)", "unknown-member"),
        ("client.subnets.metagraph(net_uid=1)", "unknown-keyword"),
        ("client.subnets.metagraph()", "missing-argument"),
        ("client.read('subnet_infoo', netuid=1)", "unknown-read"),
        ("client.execute(bt.AddStakes(netuid=1), wallet)", "unknown-export"),
        ("bt.SetWeights(net_uid=1, weights={1: 1.0})", "unknown-keyword"),
        ("client.collateral", "unknown-member"),
        ("bt.Dendrite(wallet=wallet)", "removed-neuron-networking"),
        ("bt.logging.info('x')", "legacy-logging"),
    ],
)
def test_reports_code_the_real_sdk_rejects(line: str, rule: str) -> None:
    assert rule in ids(CLIENT + line + "\n")


@pytest.mark.parametrize(
    "line",
    [
        "client.subnets.metagraph(1)",
        "client.block",
        "client.balances.get(wallet.coldkeypub.ss58_address)",
        "result = client.execute(bt.SetWeights(netuid=1, weights={1: 1.0}), wallet)",
        "[n.hotkey for n in client.subnets.metagraph(1)]",
        "bt.tao(1.5)",
        "bt.config",
        "client.read('subnet_hyperparameters', netuid=1)",
    ],
)
def test_accepts_real_v11_code(line: str) -> None:
    assert ids(CLIENT + line + "\n") == []


def test_async_client_exposes_what_the_blocking_one_does_not() -> None:
    code = (
        "import bittensor as bt\n"
        "async def main():\n"
        "    async with bt.Subtensor('test') as client:\n"
        "        client.collateral\n"
    )
    assert ids(code) == []


def test_unrelated_objects_are_left_alone() -> None:
    code = (
        "import bittensor as bt\n"
        "class Chain:\n"
        "    def set_weights(self): ...\n"
        "    async def metagraph(self): ...\n"
        "def run(chain: Chain, config, db):\n"
        "    chain.set_weights()\n"
        "    chain.metagraph()\n"
        "    print(config.subtensor.chain_endpoint, db.query('x'))\n"
    )
    assert ids(code) == []


def test_code_without_the_sdk_is_never_flagged() -> None:
    assert ids("class bt: ...\nbt.Axon()\nsubmit.metagraph()\n") == []


def test_guessed_receivers_are_marked_likely() -> None:
    code = "import bittensor as bt\ndef f(subtensor):\n    subtensor.get_current_block()\n"
    (finding,) = scan_content(code, source="a.py")
    assert finding.confidence is Confidence.LIKELY


def test_attributes_set_in_init_are_tracked_across_methods() -> None:
    code = (
        "import bittensor as bt\n"
        "class V:\n"
        "    def __init__(self):\n"
        "        self.chain = bt.Subtensor()\n"
        "    def run(self):\n"
        "        return self.chain.get_current_block()\n"
    )
    (finding,) = scan_content(code, source="a.py")
    assert (finding.line, finding.confidence) == (6, Confidence.RESOLVED)


def test_comments_and_strings_are_not_code() -> None:
    assert ids(CLIENT + "# bt.Axon()\nnote = 'bt.Dendrite()'\n") == []


def test_inline_suppression() -> None:
    line = "client.get_current_block()  # subnetready: ignore[legacy-client-method]\n"
    assert ids(CLIENT + line) == []
    assert ids(CLIENT + line.replace("legacy-client-method", "other-rule")) != []


def test_markdown_python_blocks_are_checked_at_their_real_line() -> None:
    text = "# Guide\n\n```python\nimport bittensor as bt\nbt.Axon()\n```\n"
    (finding,) = scan_content(text, source="README.md")
    assert (finding.rule_id, finding.line) == ("removed-neuron-networking", 5)


def test_unparsable_python_raises() -> None:
    with pytest.raises(SyntaxError):
        scan_content("import bittensor as bt\nprint 'x'\n", source="a.py")
