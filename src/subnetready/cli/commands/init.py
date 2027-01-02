"""``subnetready init`` — start a subnet that is v11 from the first line."""

from pathlib import Path
from typing import Annotated

import typer
from rich.console import Console
from rich.markup import escape

from subnetready.infrastructure.scaffold import create_subnet, refresh_localnet

TargetArg = Annotated[Path, typer.Argument(help="New directory; its name becomes the project's.")]
NetuidOpt = Annotated[int, typer.Option("--netuid", min=0, max=65535, help="Default netuid.")]
RefreshOpt = Annotated[
    bool,
    typer.Option(
        "--refresh-localnet",
        help="Only update scripts/localnet.py in a subnet made earlier. Keeps the old one.",
    ),
]


def register(app: typer.Typer) -> None:
    """Register the init command on the Typer app."""

    @app.command(name="init")
    def init(target: TargetArg, netuid: NetuidOpt = 1, refresh: RefreshOpt = False) -> None:
        """Create a working v11 subnet: signed miner, validator, tests, localnet run."""
        console = Console()
        try:
            if refresh:
                kept = refresh_localnet(target.resolve())
                said = f"Updated. The old script is {kept}." if kept else "Already up to date."
                console.print(escape(said), soft_wrap=True)
                return
            written = create_subnet(target.resolve(), netuid=netuid)
        except (ValueError, FileExistsError) as error:
            raise typer.BadParameter(str(error)) from error
        console.print(f"Created {len(written)} files in [bold]{escape(str(target))}[/].")
        console.print(f"Next: cd {escape(str(target))} && uv run pytest", soft_wrap=True)


__all__ = ["register"]
