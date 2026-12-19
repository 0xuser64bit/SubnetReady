"""``subnetready doctor`` — machine-readable readiness report."""

import json
from typing import Annotated

import typer
from rich.console import Console

from subnetready.domain.rules import get_rules
from subnetready.infrastructure.scan import load_catalog

JsonFlag = Annotated[
    bool,
    typer.Option("--json", help="Emit machine-readable JSON (recommended for agents and CI)."),
]


def build_report() -> dict[str, object]:
    """Return a machine-readable report of the active rule catalog."""
    catalog = load_catalog("rules.json")
    rules = get_rules()
    return {
        "product": "subnetready",
        "capability": "sdk-compatibility-doctor",
        "sdk_target": catalog.get("sdk_version"),
        "source": catalog.get("source"),
        "rule_count": len(rules),
        "severity_counts": {
            severity: sum(1 for rule in rules if rule.severity.value == severity)
            for severity in ("critical", "high", "medium", "low")
        },
        "rules": [rule.id for rule in rules],
        "usage": "subnetready scan PATH --json",
    }


def register(app: typer.Typer) -> None:
    """Register the doctor command on the Typer app."""

    @app.command(name="doctor")
    def doctor(json_output: JsonFlag = False) -> None:
        """Report the active v11 migration rule catalog and how to run a scan."""
        report = build_report()
        console = Console()
        if json_output:
            console.print_json(json.dumps(report, indent=2))
        else:
            console.print("[bold]SubnetReady SDK compatibility doctor[/bold]")
            console.print(f"SDK target: {report['sdk_target']}")
            console.print(f"Active rules: {report['rule_count']}")
            console.print("Run [bold]subnetready scan PATH[/bold] to check a project.")


__all__ = ["build_report", "register"]
