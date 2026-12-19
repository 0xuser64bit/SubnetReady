"""CLI behavior through Typer's CliRunner."""

from typer.testing import CliRunner

from subnetready.cli.app import app

runner = CliRunner()


def test_help_lists_diagnose() -> None:
    result = runner.invoke(app, ["--help"])
    assert result.exit_code == 0
    assert "diagnose" in result.stdout
    assert "Developer infrastructure toolkit" in result.stdout


def test_version_option() -> None:
    result = runner.invoke(app, ["--version"])
    assert result.exit_code == 0
    assert "subnetready 0.1.0" in result.stdout


def test_diagnose_is_placeholder() -> None:
    result = runner.invoke(app, ["diagnose"])
    assert result.exit_code == 0
    assert "not yet implemented" in result.stdout
