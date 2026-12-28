"""``subnetready explain`` — look up one symbol in the recorded SDK surface."""

import json
from typing import Annotated

import typer
from rich.console import Console
from rich.markup import escape

from subnetready.cli.commands.scan import JsonFlag
from subnetready.domain.lookup import explain as lookup

SymbolArg = Annotated[
    str,
    typer.Argument(
        help="For example: bt.AddStake, client.subnets.metagraph, get_balance, 'btcli stake add'."
    ),
]


def register(app: typer.Typer) -> None:
    """Register the explain command on the Typer app."""

    @app.command(name="explain")
    def explain(symbol: SymbolArg, json_output: JsonFlag = False) -> None:
        """Show whether a symbol exists in v11, its signature, or its replacement."""
        answer = lookup(symbol)
        if json_output:
            typer.echo(json.dumps(answer, indent=2))
        else:
            console = Console()
            status = str(answer["status"])
            color = {"current": "green", "removed": "yellow"}.get(status, "red")
            console.print(
                f"[bold]{escape(str(answer['query']))}[/]  [{color}]{status}[/]", emoji=False
            )
            for key, value in answer.items():
                if key not in {"query", "status"} and value:
                    shown = ", ".join(map(str, value)) if isinstance(value, list) else str(value)
                    console.print(
                        f"  [dim]{key.replace('_', ' ')}:[/] {escape(shown)}",
                        emoji=False,
                        soft_wrap=True,
                    )
        raise typer.Exit(int(answer["status"] == "unknown"))


__all__ = ["register"]
