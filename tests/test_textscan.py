"""Pins, environment variables, and btcli commands."""

import pytest

from subnetready.domain.rules import scan_content
from subnetready.domain.textscan import classify_pin


def ids(text: str, source: str) -> list[str]:
    return [finding.rule_id for finding in scan_content(text, source=source)]


@pytest.mark.parametrize(
    ("spec", "kind"),
    [
        ("==10.5.0", "legacy"),
        (">=9,<11", "legacy"),
        ("~=10.1", "legacy"),
        ("^10.2", "legacy"),
        ("==10.*", "legacy"),
        ("<11", "legacy"),
        (">=10", "open"),
        ("", "open"),
        (">=11,<12", "current"),
        ("==11.3.17", "current"),
        ("~=11.0", "current"),
        ("^11.0", "current"),
        (">=12", "current"),
        (">=11.1,<11.3", "current"),
        (">=11.3.18,<11.4", "current"),
        (">11.2,!=11.2.1,<11.3", "current"),
        (">=10.6", "open"),
        (">10,<11", "legacy"),
    ],
)
def test_classify_pin(spec: str, kind: str) -> None:
    assert classify_pin(spec) == kind


@pytest.mark.parametrize(
    ("text", "source", "rule"),
    [
        ("bittensor==9.0.0\n", "requirements.txt", "pinned-v10"),
        ('[tool.poetry.dependencies]\nbittensor = "^10.0"\n', "pyproject.toml", "pinned-v10"),
        ('[project]\ndependencies = [\n  "bittensor",\n]\n', "pyproject.toml", "open-pin"),
        ("bittensor-cli==9.1\n", "requirements.txt", "legacy-cli-package"),
        ("export BT_SUBTENSOR_NETWORK=test\n", "run.sh", "legacy-env-var"),
        ("btcli wallet list --wallet.name a\n", "run.sh", "legacy-btcli-option"),
        ("btcli stake transfer --destination-hotkey x\n", "run.sh", "unknown-btcli-option"),
        ("btcli root boost --netuid 1\n", "run.sh", "unknown-btcli-command"),
        ("btcli frobnicate\n", "run.sh", "unknown-btcli-command"),
    ],
)
def test_reports(text: str, source: str, rule: str) -> None:
    assert rule in ids(text, source)


@pytest.mark.parametrize(
    ("text", "source"),
    [
        ('[project]\nkeywords = [\n  "bittensor",\n]\n', "pyproject.toml"),
        ('[[tool.mypy.overrides]]\nmodule = [\n  "bittensor",\n]\n', "pyproject.toml"),
        ('log "rerun btcli directly for details"\n', "run.sh"),
        ("btcli service call --netuid 1 chat --model m\n", "run.sh"),
        ("btcli stake add --netuid 1 --mev-shield/--no-mev-shield\n", "run.sh"),
        ("btcli stake add --netuid 1 --amount 5\n", "run.sh"),
        ("btcli <command> --wallet.name x\n", "run.sh"),
        ("# btcli wallet list --wallet.name a\n", "run.sh"),
        ("run btcli wallet list --wallet.name a\n", "README.md"),
    ],
)
def test_ignores(text: str, source: str) -> None:
    assert ids(text, source) == []


def test_continued_commands_are_joined() -> None:
    assert ids("btcli stake add \\\n  --wallet.name a\n", "run.sh") == ["legacy-btcli-option"]
