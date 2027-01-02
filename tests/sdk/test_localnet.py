"""The generated ``scripts/localnet.py``, against the real SDK's calls and a chain that freezes."""

import asyncio
import importlib.util
import sys
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from unittest.mock import MagicMock

import pytest

bt = pytest.importorskip("bittensor")

from subnetready.infrastructure.scaffold import create_subnet  # noqa: E402

FROZEN = "Admin operation is prohibited during the protected weights window"


@pytest.fixture
def localnet(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Any:
    root = tmp_path / "frozen-subnet"
    create_subnet(root, netuid=1)
    # The subnet's own packages are not installed here, and nothing below uses them.
    for name in ("fastapi", "uvicorn", "frozen_subnet", "frozen_subnet.miner"):
        monkeypatch.setitem(sys.modules, name, MagicMock())
    spec = importlib.util.spec_from_file_location("localnet", root / "scripts" / "localnet.py")
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class Chain:
    """A local chain: an epoch every 10 blocks, and owners locked out for 10 blocks before each."""

    def __init__(self) -> None:
        self.window = 10
        self.commit_reveal = True

    async def compose(self, call: Any) -> Any:
        return call

    async def submit_call(self, call: Any, signer: Any) -> Any:
        assert signer.ss58_address == bt.keyfiles.Keypair.create_from_uri("//Alice").ss58_address
        assert (call.module, call.function) == ("Sudo", "sudo")
        inner = call.params["call"]
        assert inner.function == "sudo_set_admin_freeze_window"
        self.window = inner.params["window"]
        return SimpleNamespace(raise_for_failure=lambda: None)

    async def execute(self, intent: Any, signer: Any) -> Any:
        if self.window >= 10:
            pytest.fail(f"the owner has one block in ten to get in by luck: {FROZEN}")
        assert (intent.name, intent.value) == ("commit_reveal_weights_enabled", False)
        self.commit_reveal = intent.value
        return SimpleNamespace(raise_for_failure=lambda: None)


def test_the_owner_does_not_need_luck_to_turn_commit_reveal_off(localnet: Any) -> None:
    chain = Chain()
    asyncio.run(localnet.show_weights(chain, localnet.Role("//owner"), 2))
    assert not chain.commit_reveal
