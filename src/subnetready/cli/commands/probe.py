"""``subnetready btauth probe`` — attack your own miner before others do."""

import json
from typing import Annotated

import typer
from rich.console import Console
from rich.markup import escape

from subnetready.cli.commands.scan import JsonFlag
from subnetready.domain.probe import Verdict, judge
from subnetready.integrations.btauth_probe import (
    ProbeSetupError,
    Target,
    check_target,
    load_signer,
)
from subnetready.integrations.btauth_probe import probe as send_probe

UrlArg = Annotated[str, typer.Argument(help="Endpoint, e.g. http://127.0.0.1:8091/generate")]
ReceiverOpt = Annotated[str, typer.Option("--receiver", help="The miner's hotkey SS58 address.")]
BodyOpt = Annotated[str, typer.Option("--body", help="A JSON body the endpoint accepts.")]
WalletOpt = Annotated[
    str | None,
    typer.Option("--wallet", help="Sign with this wallet. Default: a throwaway key."),
]
HotkeyOpt = Annotated[str, typer.Option("--hotkey", help="Hotkey name in that wallet.")]
UriOpt = Annotated[
    str | None,
    typer.Option("--dev-uri", help="Sign with a development key such as //Alice (localnet)."),
]
TimeoutOpt = Annotated[
    float, typer.Option("--timeout", min=0.1, help="Seconds to wait for each answer.")
]

_STYLE = {
    Verdict.PASS: ("green", "pass"),
    Verdict.FAIL: ("bold red", "FAIL"),
    Verdict.UNKNOWN: ("yellow", "????"),
}


def register(app: typer.Typer) -> None:
    """Register the probe command on the btauth sub-application."""

    @app.command(name="probe")
    def probe(
        url: UrlArg,
        receiver: ReceiverOpt,
        body: BodyOpt = '{"prompt": "hello"}',
        wallet: WalletOpt = None,
        hotkey: HotkeyOpt = "default",
        dev_uri: UriOpt = None,
        timeout: TimeoutOpt = 10.0,
        json_output: JsonFlag = False,
    ) -> None:
        """Send 14 signed, forged and replayed requests to a miner you operate.

        Exits 1 if a hostile request gets through or a valid one is refused, and
        2 if the result is inconclusive.
        """
        console = Console()
        target = Target(url=url, receiver=receiver, body=body.encode(), timeout=timeout)
        try:
            check_target(target)
            results = judge(send_probe(target, load_signer(wallet, hotkey, dev_uri)))
        except ProbeSetupError as error:
            Console(stderr=True).print(f"[red]{escape(str(error))}[/]")
            raise typer.Exit(2) from error
        verdicts = {result.verdict for result in results}
        code = 1 if Verdict.FAIL in verdicts else 2 if Verdict.UNKNOWN in verdicts else 0
        if json_output:
            payload = {"url": url, "results": [result.as_dict() for result in results]}
            typer.echo(json.dumps(payload, indent=2))
            raise typer.Exit(code)
        for result in results:
            color, label = _STYLE[result.verdict]
            console.print(
                f"[{color}]{label}[/]  {result.case.title:<42} [dim]{result.status or 'none'}[/]"
                + (f"  {escape(result.note)}" if result.note else ""),
                soft_wrap=True,
            )
        passed = sum(result.verdict is Verdict.PASS for result in results)
        console.print(f"\n[bold]{passed} of {len(results)} checks passed.[/]")
        raise typer.Exit(code)


__all__ = ["register"]
