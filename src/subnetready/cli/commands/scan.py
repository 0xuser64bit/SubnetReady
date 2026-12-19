"""``subnetready scan`` — scan a project for v10-era Bittensor assumptions."""

import json
from pathlib import Path
from typing import Annotated

import typer
from rich.console import Console
from rich.table import Table

from subnetready.domain.models import ScanResult
from subnetready.infrastructure.scan import scan_path

ScanPath = Annotated[
    Path,
    typer.Argument(
        help="File or directory to scan (defaults to the current directory).",
        exists=True,
        file_okay=True,
        dir_okay=True,
        readable=True,
        resolve_path=True,
    ),
]
JsonFlag = Annotated[bool, typer.Option("--json", help="Emit machine-readable JSON.")]

_SEVERITY_COLORS = {
    "critical": "bold red",
    "high": "red",
    "medium": "yellow",
    "low": "green",
}


def render_scan(result: ScanResult, *, console: Console) -> None:
    """Render a scan result as a Rich table."""
    if not result.findings:
        console.print(
            f"[green]No v10-era patterns found.[/green] Scanned {result.files_scanned} file(s)."
        )
        return

    table = Table(title="Bittensor v11 migration findings", show_lines=True)
    table.add_column("Severity", style="bold")
    table.add_column("Location")
    table.add_column("Rule")
    table.add_column("Fix")

    for finding in result.findings:
        color = _SEVERITY_COLORS.get(finding.severity.value, "white")
        table.add_row(
            f"[{color}]{finding.severity.value.upper()}[/{color}]",
            f"{finding.source}:{finding.line}",
            f"{finding.title}\n[dim]{finding.matched}[/dim]",
            finding.replacement,
        )

    console.print(table)
    counts = ", ".join(f"{key}: {value}" for key, value in result.counts.items() if value)
    console.print(
        f"Scanned {result.files_scanned} file(s); {len(result.findings)} finding(s). {counts}"
    )
    console.print(
        "[dim]Findings are static checks. Verify changes with the official docs: "
        "https://www.bittensor.com/docs/migration[/dim]"
    )


def run_scan(path: Path, *, json_output: bool, console: Console) -> None:
    """Implementation shared by the ``scan`` and ``diagnose`` commands."""
    result = scan_path(path)
    if json_output:
        console.print_json(json.dumps(result.as_dict(), indent=2))
    else:
        render_scan(result, console=console)


def register(app: typer.Typer) -> None:
    """Register the scan command on the Typer app."""

    @app.command(name="scan")
    def scan(path: ScanPath = Path("."), json_output: JsonFlag = False) -> None:
        """Scan a file or directory for v10-era Bittensor SDK assumptions."""
        run_scan(path, json_output=json_output, console=Console())


__all__ = ["JsonFlag", "ScanPath", "register", "render_scan", "run_scan"]
