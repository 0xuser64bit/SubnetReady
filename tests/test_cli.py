"""CLI behavior through Typer's CliRunner."""

import json
from pathlib import Path

from typer.testing import CliRunner

from subnetready.cli.app import app

runner = CliRunner()


def test_help_lists_commands() -> None:
    result = runner.invoke(app, ["--help"])
    assert result.exit_code == 0
    for command in ("scan", "diagnose", "doctor", "btauth"):
        assert command in result.stdout
    assert "Developer infrastructure toolkit" in result.stdout


def test_version_option() -> None:
    result = runner.invoke(app, ["--version"])
    assert result.exit_code == 0
    assert "subnetready 0.1.0" in result.stdout


def test_scan_json_reports_findings(tmp_path: Path) -> None:
    (tmp_path / "legacy.py").write_text("sub = bt.AsyncSubtensor()\n", encoding="utf-8")
    result = runner.invoke(app, ["scan", str(tmp_path), "--json"])
    assert result.exit_code == 0
    payload = json.loads(result.stdout)
    assert payload["files_scanned"] == 1
    assert any(item["rule_id"] == "async-subtensor" for item in payload["findings"])


def test_scan_clean_project(tmp_path: Path) -> None:
    (tmp_path / "clean.py").write_text("client = bt.Subtensor()\n", encoding="utf-8")
    result = runner.invoke(app, ["scan", str(tmp_path)])
    assert result.exit_code == 0
    assert "No v10-era patterns found" in result.stdout


def test_diagnose_alias_runs_scan(tmp_path: Path) -> None:
    (tmp_path / "legacy.py").write_text("x = bt.Axon()\n", encoding="utf-8")
    result = runner.invoke(app, ["diagnose", str(tmp_path), "--json"])
    assert result.exit_code == 0
    payload = json.loads(result.stdout)
    assert any(item["rule_id"] == "removed-neuron-networking" for item in payload["findings"])


def test_doctor_json_lists_rules() -> None:
    result = runner.invoke(app, ["doctor", "--json"])
    assert result.exit_code == 0
    payload = json.loads(result.stdout)
    assert payload["capability"] == "sdk-compatibility-doctor"
    assert payload["rule_count"] >= 10


def test_btauth_golden_json_matches() -> None:
    result = runner.invoke(app, ["btauth", "golden", "--scheme", "sr25519", "--json"])
    assert result.exit_code == 0
    payload = json.loads(result.stdout)
    assert payload["valid"] is True
    assert payload["golden_match"] is True
    assert "btauth/1" in payload["payload"]


def test_btauth_payload_requires_sender() -> None:
    result = runner.invoke(app, ["btauth", "payload", "--body", "{}"])
    assert result.exit_code != 0


def test_btauth_payload_unbound_receiver() -> None:
    result = runner.invoke(
        app,
        [
            "btauth",
            "payload",
            "--method",
            "GET",
            "--target",
            "/health",
            "--body",
            "",
            "--nonce",
            "1",
            "--sender",
            "5F...",
            "--json",
        ],
    )
    assert result.exit_code == 0
    payload = json.loads(result.stdout)
    assert payload["payload"].endswith("-")
    assert payload["valid"] is True


def test_unknown_command_fails() -> None:
    result = runner.invoke(app, ["not-a-command"])
    assert result.exit_code != 0
