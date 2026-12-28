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


@pytest.mark.parametrize(
    ("line", "rule", "fixable"),
    [
        ("from bittensor_wallet import Wallet", "legacy-wallet-package", True),
        ("from bittensor_wallet import Keypair", "legacy-wallet-package", True),
        # The two names live in different v11 modules, so no single rewrite is right.
        ("from bittensor_wallet import Wallet, Keypair", "legacy-wallet-package", False),
        ("import bittensor_cli", "legacy-cli-package", False),
        ("from bittensor.core.subtensor import Subtensor", "removed-module", True),
        ("from bittensor.core.axon import Axon", "removed-neuron-networking", False),
        ("from bittensor.utils.btlogging import logging", "legacy-logging", False),
        ("from bittensor.utils.weight_utils import process_weights", "weight-utils", False),
        ("import bittensor.nonsense", "unknown-export", False),
        ("from bittensor.http_auth import verifyy", "unknown-member", False),
    ],
)
def test_reports_imports_v11_does_not_have(line: str, rule: str, fixable: bool) -> None:
    (finding,) = scan_content(line + "\n", source="a.py")
    assert (finding.rule_id, bool(finding.edits)) == (rule, fixable)


@pytest.mark.parametrize(
    ("line", "rule", "matched"),
    [
        ("bt.ErrorCode.NOPE_X", "unknown-member", "bt.ErrorCode.NOPE_X"),
        ("bt.Subtensor.add_args(parser)", "legacy-config", "Subtensor.add_args"),
        ("bt.config()", "legacy-config", "bt.config(...)"),
        ("bt.metagraph(1)", "legacy-metagraph-field", "bt.metagraph(...)"),
        ("bt.http_auth(1)", "unknown-export", "bt.http_auth(...)"),
        ("bt.storage.SubtensorModul", "unknown-chain-item", "bt.storage.SubtensorModul"),
        ("bt.storage.SubtensorModule.X", "unknown-chain-item", "bt.storage.SubtensorModule.X"),
        ("bt.calls.SubtensorModule.set_weights(nope=1)", "unknown-keyword", "nope="),
        ("client.subnets.metagraph(1).S", "legacy-metagraph-field", None),
        ("client.subnets.metagraph(1).nope", "unknown-member", None),
        ("bt.intents.build('set_weightz', {})", "unknown-operation", "'set_weightz'"),
        ("bt.intents.build('set_weights', {'net_uid': 1})", "unknown-operation", "'net_uid'"),
        ("bt.intents.build('set_weights', {})", "missing-argument", None),
        ("client.read('subnet', net=1)", "unknown-read", "net="),
        ("n = client.subnets.metagraph(1).neurons[0]\nn.emission.tao", "alpha-as-tao", None),
        ("match client:\n    case bt.Nope: ...", "unknown-export", "bt.Nope"),
    ],
)
def test_names_the_part_that_is_wrong(line: str, rule: str, matched: str | None) -> None:
    found = {item.rule_id: item.matched for item in scan_content(CLIENT + line, source="a.py")}
    assert rule in found
    assert matched is None or found[rule] == matched


def test_conflicting_attribute_types_are_not_guessed() -> None:
    code = (
        "class Miner:\n"
        "    def __init__(self, other):\n"
        "        self.chain = bt.Subtensor('test')\n"
        "        {}\n"
        "    def run(self):\n"
        "        self.chain.nope()\n"
    )
    assert ids(CLIENT + code.format("pass")) == ["unknown-member"]
    assert ids(CLIENT + code.format("self.chain = bt.Wallet()")) == []
