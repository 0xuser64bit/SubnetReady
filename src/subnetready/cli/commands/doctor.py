"""``subnetready doctor`` — what this build knows and how current it is."""

import json
from collections import Counter
from typing import Annotated

import typer
from rich.console import Console
from rich.markup import escape
from rich.table import Table

from subnetready.cli.commands.scan import SEVERITY_COLORS, JsonFlag
from subnetready.domain.catalog import get_rules
from subnetready.domain.surface import MIGRATION_URL, get_surface

RuleArg = Annotated[str | None, typer.Argument(help="Show one rule in full.")]


def build_report() -> dict[str, object]:
    """Return a machine-readable description of the rules and SDK surface."""
    rules = get_rules()
    surface = get_surface()
    severities = Counter(rule.severity.value for rule in rules)
    return {
        "product": "subnetready",
        "capability": "sdk-compatibility-doctor",
        "sdk_target": surface.version,
        "legacy_sdk": surface.legacy_version,
        "source": MIGRATION_URL,
        "surface": surface.stats(),
        "rule_count": len(rules),
        "severity_counts": {
            name: severities[name] for name in ("critical", "high", "medium", "low")
        },
        "rules": [rule.id for rule in rules],
        "usage": "subnetready scan PATH --json",
    }


def register(app: typer.Typer) -> None:
    """Register the doctor command on the Typer app."""

    @app.command(name="doctor")
    def doctor(rule_id: RuleArg = None, json_output: JsonFlag = False) -> None:
        """List the rules and the SDK surface this build checks against."""
        rules = {rule.id: rule for rule in get_rules()}
        console = Console()
        if rule_id is not None:
            if rule_id not in rules:
                msg = f"unknown rule {rule_id!r}; run `subnetready doctor` to list rules"
                raise typer.BadParameter(msg)
            rule = rules[rule_id]
            if json_output:
                typer.echo(json.dumps(rule.as_dict(), indent=2))
                return
            console.print(f"[bold]{rule.title}[/] [dim]{rule.id} · {rule.severity.value}[/]")
            console.print(f"{escape(rule.message)}\n[green]→[/] {escape(rule.replacement)}")
            console.print(f"\nExample\n{rule.example}\n\n{rule.source}", markup=False)
            return
        report = build_report()
        if json_output:
            typer.echo(json.dumps(report, indent=2))
            return
        table = Table(box=None, pad_edge=False)
        table.add_column("Severity")
        table.add_column("Rule")
        table.add_column("What it catches")
        for rule in rules.values():
            color = SEVERITY_COLORS[rule.severity]
            table.add_row(f"[{color}]{rule.severity.value}[/]", rule.id, rule.title)
        console.print(table)
        stats = ", ".join(f"{count} {name}" for name, count in get_surface().stats().items())
        console.print(f"\nSDK surface: bittensor {report['sdk_target']} ({stats}).")


__all__ = ["build_report", "register"]
