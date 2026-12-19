"""Command-line interface for SubnetReady.

The foundation deliberately exposes only help, version, and a clearly labeled
placeholder command. No product diagnostics are performed here.
"""

import typer
from rich.console import Console

from subnetready.domain.version import get_version

app = typer.Typer(
    name="subnetready",
    help="Developer infrastructure toolkit for Bittensor SDK v11 (foundation).",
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


@app.command()
def diagnose() -> None:
    """Placeholder for future SDK compatibility diagnostics."""
    console.print(
        "[yellow]diagnose is not yet implemented in the foundation.[/yellow] "
        "See docs/product-brief.md for planned capabilities."
    )


def main() -> None:
    """Console script entry point."""
    app()


__all__ = ["app", "diagnose", "main", "version_callback"]
