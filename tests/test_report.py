"""Machine-readable output."""

from typing import Any

from subnetready.domain.models import ScanResult
from subnetready.domain.report import (
    fingerprint,
    new_findings,
    to_github,
    to_markdown,
    to_sarif,
)
from subnetready.domain.rules import scan_content

CODE = "import bittensor as bt\nbt.Axon()\nbt.logging.info('x')\n"
FINDINGS = scan_content(CODE, source="neurons/a,b.py")
RESULT = ScanResult(findings=FINDINGS, files_scanned=1, files_skipped=0)


def test_sarif_results_reference_declared_rules() -> None:
    log: dict[str, Any] = to_sarif(RESULT, version="1.2.3")
    run = log["runs"][0]
    rules = run["tool"]["driver"]["rules"]
    assert len(run["results"]) == len(FINDINGS)
    for item in run["results"]:
        assert rules[item["ruleIndex"]]["id"] == item["ruleId"]
        assert item["level"] in {"error", "warning", "note"}
        assert item["locations"][0]["physicalLocation"]["region"]["startLine"] >= 1


def test_github_annotations_escape_properties() -> None:
    lines = to_github(RESULT).splitlines()
    assert len(lines) == len(FINDINGS)
    assert all(line.startswith(("::error ", "::warning ", "::notice ")) for line in lines)
    assert "file=neurons/a%2Cb.py" in lines[0]


def test_markdown_escapes_table_cells() -> None:
    assert "`neurons/a,b.py:2`" in to_markdown(RESULT)


def test_fingerprints_survive_line_moves_and_count_duplicates() -> None:
    moved = scan_content("\n\n" + CODE, source="neurons/a,b.py")
    baseline = [fingerprint(finding) for finding in FINDINGS]
    assert new_findings(moved, baseline) == ([], len(FINDINGS))
    twice = scan_content(CODE + "bt.Axon()\n", source="neurons/a,b.py")
    fresh, _ = new_findings(twice, baseline)
    assert [finding.rule_id for finding in fresh] == ["removed-neuron-networking"]
