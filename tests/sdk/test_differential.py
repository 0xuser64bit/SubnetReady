"""The checker must agree with the real SDK, not with our idea of it.

Each case runs the same line twice: through the static checker, and for real
against the installed ``bittensor`` package. No case reaches the network: they
all fail, or finish, before any connection is opened.
"""

import inspect
from typing import Any

import pytest

bt = pytest.importorskip("bittensor")

from subnetready.domain.lookup import explain  # noqa: E402
from subnetready.domain.rules import scan_content  # noqa: E402
from subnetready.domain.surface import get_surface  # noqa: E402

SURFACE = get_surface()
PREFIX = "import bittensor as bt\nclient = bt.Subtensor('local')\n"

REJECTED = [
    "bt.Axon()",
    "bt.Dendrite()",
    "bt.AsyncSubtensor()",
    "bt.logging.info('x')",
    "bt.AddStakes",
    "bt.SetWeights(net_uid=1, weights={1: 1.0})",
    "bt.SetWeights(netuid=1)",
    "bt.AddStake(netuid=1, hotkey='5F', amount_tao=1.0)",
    "bt.Balance.from_tao(1, 5)",
    "bt.alpha(1, 5).tao",
    "client.get_current_block()",
    "client.metagraph(1)",
    "client.collateral",
    "client.subnets.metagraf(1)",
    "client.subnets.metagraph(net_uid=1)",
    "client.subnets.metagraph()",
    "client.read('subnet_infoo', netuid=1)",
    "bt.calls.SubtensorModule.set_weightz",
    "from bittensor.core.subtensor import Subtensor",
    "from bittensor.utils.weight_utils import normalize_max_weight",
]
ACCEPTED = [
    "bt.SetWeights(netuid=1, weights={1: 1.0})",
    "bt.AddStake(netuid=1, hotkey_ss58='5F', amount_tao=1.0)",
    "bt.tao(1.5) + bt.tao(2)",
    "bt.alpha(1, 5).alpha",
    "bt.http_auth.sign",
    "bt.http_auth.configure_verifier",
    "client.subnets.metagraph",
    "client.balances.get",
    "client.execute",
    "from bittensor.http_auth import AuthError, verify",
]


def flagged(line: str) -> bool:
    return bool(scan_content(f"{PREFIX}{line}\n", source="case.py"))


def raises(line: str) -> bool:
    try:
        exec(compile(f"{PREFIX}{line}\n", "<case>", "exec"), {})
    except Exception:
        return True
    return False


def test_installed_sdk_is_the_recorded_one() -> None:
    assert bt.__version__ == SURFACE.version, "run `make surface` for the new release"


@pytest.mark.parametrize("line", REJECTED)
def test_sdk_rejects_and_checker_flags(line: str) -> None:
    assert raises(line)
    assert flagged(line)


@pytest.mark.parametrize("line", ACCEPTED)
def test_sdk_accepts_and_checker_is_silent(line: str) -> None:
    assert not raises(line)
    assert not flagged(line)


def constructors() -> list[str]:
    names = []
    for name in SURFACE.exports:
        value = getattr(bt, name)
        if inspect.isclass(value) and issubclass(value, bt.Intent) and value is not bt.Intent:
            names.append(name)
    return sorted(names)


@pytest.mark.parametrize("name", constructors())
def test_every_intent_rejects_an_invented_keyword(name: str) -> None:
    """One generated case per transaction type the SDK exports."""
    parameters = inspect.signature(getattr(bt, name)).parameters.values()
    required = [p.name for p in parameters if p.default is p.empty and p.kind != p.VAR_KEYWORD]
    arguments = ", ".join(f"{parameter}=1" for parameter in required)
    line = f"bt.{name}({arguments + ', ' if arguments else ''}invented_kwarg=1)"
    assert raises(line)
    assert flagged(line)
    assert explain(f"bt.{name}")["status"] == "current"


def leaf_commands() -> dict[str, Any]:
    """Resolve every command through the real CLI, once."""
    import typer
    from bittensor.cli import main

    app = next(value for value in vars(main).values() if isinstance(value, typer.Typer))
    root = typer.main.get_command(app)
    leaves = {}
    for path in SURFACE.btcli_commands():
        command: Any = root
        for word in path.split():
            context = command.context_class(command, info_name=word)
            command = command.get_command(context, word)
        leaves[path] = command
    return leaves


def real_parser_accepts(command: Any, arguments: list[str]) -> bool:
    """Parse for real, without running the command.

    A second, invented option guarantees that parsing fails; the option the
    error names tells us whether ours was accepted.
    """
    try:
        command.make_context("x", [*arguments, "--invented-option"])
    except Exception as error:
        return str(error.option_name) == "--invented-option"  # type: ignore[attr-defined]
    raise AssertionError("the invented option was accepted")


def test_every_btcli_command_agrees_on_shared_options() -> None:
    options = {
        "--wallet": True, "--wallet.name": True, "--wallet-name": True, "--network": True,
        "--subtensor.network": True, "--json": False, "--json-output": False, "--yes": False,
        "--no-prompt": False,
    }  # fmt: skip
    disagreements = []
    for path, command in leaf_commands().items():
        if SURFACE.btcli_passthrough(path):
            continue
        for option, takes_value in options.items():
            arguments = [option, "x"] if takes_value else [option]
            real = real_parser_accepts(command, arguments)
            line = f"btcli {path} {' '.join(arguments)}"
            checked = not scan_content(f"{line}\n", source="case.sh")
            if real != checked:
                disagreements.append((path, option, real, checked))
    assert disagreements == []


@pytest.mark.parametrize("score", [float("nan"), float("inf"), -1.0])
def test_one_bad_score_makes_the_sdk_refuse_everybodys(score: float) -> None:
    """The forgers call this "poisoned", and the banknote says nobody is paid."""
    from bittensor.intents.weights import normalize

    assert normalize([1, 2], [1.0, 1.0])[0] == [1, 2]
    with pytest.raises(bt.BittensorError, match="finite"):
        normalize([1, 2, 3], [1.0, 1.0, score])
