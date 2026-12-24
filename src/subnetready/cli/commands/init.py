"""``subnetready init`` — start a subnet that is v11 from the first line."""

from pathlib import Path
from typing import Annotated

import typer
from rich.console import Console
from rich.markup import escape

from subnetready.infrastructure.scaffold import create_subnet

TargetArg = Annotated[Path, typer.Argument(help="New directory; its name becomes the project's.")]
NetuidOpt = Annotated[int, typer.Option("--netuid", min=0, max=65535, help="Default netuid.")]


def register(app: typer.Typer) -> None:
    """Register the init command on the Typer app."""

    @app.command(name="init")
    def init(target: TargetArg, netuid: NetuidOpt = 1) -> None:
        """Create a working v11 subnet: signed miner, validator, tests, localnet run."""
        try:
            written = create_subnet(target.resolve(), netuid=netuid)
        except (ValueError, FileExistsError) as error:
            raise typer.BadParameter(str(error)) from error
        console = Console()
        console.print(f"Created {len(written)} files in [bold]{escape(str(target))}[/].")
        console.print(f"Next: cd {escape(str(target))} && uv run pytest", soft_wrap=True)


__all__ = ["register"]
