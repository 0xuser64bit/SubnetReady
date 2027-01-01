"""Command-line interface for SubnetReady.

Commands stay thin: they parse options, call the domain or infrastructure
layer, and render the result.
"""

from pathlib import Path

import typer
from rich.console import Console

from subnetready.cli.commands import btauth, doctor, explain, fix, forge, init, mcp, scan
from subnetready.cli.commands.scan import FailOn, JsonFlag, OutputFormat, ScanPath
from subnetready.domain.version import get_version

app = typer.Typer(
    name="subnetready",
    help="Migrate a Bittensor subnet to SDK v11, and check that the v11 code is real.",
    add_completion=False,
    no_args_is_help=True,
)

console = Console()


def version_callback(value: bool) -> None:
    """Print the version and exit when ``--version`` is supplied."""
    if value:
        console.print(f"subnetready {get_version()}")
        raise typer.Exit()


@app.callback()
def main_callback(
    version: bool = typer.Option(
        False,
        "--version",
        callback=version_callback,
        is_eager=True,
        help="Show the SubnetReady version and exit.",
    ),
) -> None:
    """Root callback for global options."""


@app.command(name="diagnose", hidden=True)
def diagnose(path: ScanPath = Path("."), json_output: JsonFlag = False) -> None:
    """Report like ``scan`` but always exit 0 (kept for older scripts)."""
    output = OutputFormat.JSON if json_output else OutputFormat.TEXT
    scan.run_scan(path, output=output, fail_on=FailOn.NEVER, console=console)


def main() -> None:
    """Console script entry point."""
    app()


scan.register(app)
fix.register(app)
forge.register(app)
explain.register(app)
doctor.register(app)
btauth.register(app)
init.register(app)
mcp.register(app)


__all__ = ["app", "diagnose", "main", "version_callback"]
