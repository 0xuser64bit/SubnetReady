"""Behavior tests for the pure migration rule engine."""

from subnetready.domain.models import Severity
from subnetready.domain.rules import get_rules, scan_content

LEGACY_CODE = """\
import bittensor as bt
from bittensor_wallet import Wallet
from subnet import weight_utils

sub = bt.AsyncSubtensor()
bal = sub.get_balance("5F...")
result = sub.add_stake(wallet, netuid=1)
"""


def test_catalog_is_nonempty_and_unique() -> None:
    rules = get_rules()
    assert len(rules) >= 10
    assert len({rule.id for rule in rules}) == len(rules)
    assert all(rule.source.startswith("https://") for rule in rules)
    assert all(rule.pattern.pattern for rule in rules)


def test_scan_detects_known_v10_patterns() -> None:
    findings = scan_content(LEGACY_CODE, source="legacy.py")
    rule_ids = {finding.rule_id for finding in findings}
    assert {
        "legacy-wallet-package",
        "async-subtensor",
        "legacy-get-balance",
        "weight-utils",
    }.issubset(rule_ids)
    assert all(finding.source == "legacy.py" for finding in findings)


def test_findings_include_location_and_remediation() -> None:
    findings = scan_content("x = bt.Axon()\n", source="net.py")
    finding = next(item for item in findings if item.rule_id == "removed-neuron-networking")
    assert finding.line == 1
    assert finding.column == 5
    assert finding.matched == "bt.Axon"
    assert finding.replacement
    assert finding.rule_source.startswith("https://")


def test_pinned_below_v11_is_detected() -> None:
    pins = [
        "bittensor<11",
        "bittensor<11.0",
        "bittensor<=10.9",
        "bittensor==10.2.0",
        "bittensor~=10.1",
        "bittensor<10",
    ]
    for pin in pins:
        findings = scan_content(pin)
        assert any(item.rule_id == "pinned-v10" for item in findings), pin


def test_v11_and_unpinned_requirements_are_clean() -> None:
    for requirement in ["bittensor>=11,<12", "bittensor==11.3.15", "bittensor<12", "bittensor"]:
        rule_ids = {item.rule_id for item in scan_content(requirement)}
        assert "pinned-v10" not in rule_ids, requirement


def test_findings_are_sorted_by_severity_then_line() -> None:
    code = 'bittensor<10\nx = bt.logging.info("hi")\ny = bt.AsyncSubtensor()\n'
    findings = scan_content(code)
    assert [finding.severity for finding in findings] == [
        Severity.CRITICAL,
        Severity.HIGH,
        Severity.MEDIUM,
    ]


def test_clean_v11_code_produces_no_findings() -> None:
    code = """\
import bittensor as bt

async def main() -> None:
    async with bt.Subtensor() as client:
        subnets = await client.subnets.all()
"""
    assert scan_content(code) == ()


def test_multiline_match_yields_one_finding_per_line() -> None:
    code = "a = bt.logging.info('x')\nb = bt.logging.debug('y')\n"
    findings = [item for item in scan_content(code) if item.rule_id == "legacy-logging"]
    assert [item.line for item in findings] == [1, 2]
