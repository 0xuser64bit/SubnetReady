"""``subnetready btauth`` — inspect ``btauth/1`` signed-request payloads."""

import json
from typing import Annotated

import typer
from rich.console import Console

from subnetready.cli.commands import probe
from subnetready.domain.auth import (
    AuthInput,
    check_shape,
    get_golden_vector,
    golden_request,
    matches_golden,
)

JsonFlag = Annotated[bool, typer.Option("--json", help="Emit machine-readable JSON.")]
MethodOpt = Annotated[str, typer.Option("--method", help="HTTP method (uppercased in payload).")]
TargetOpt = Annotated[
    str,
    typer.Option("--target", help="Percent-encoded request target, path plus query."),
]
BodyOpt = Annotated[
    str,
    typer.Option("--body", help="Raw request body text (hashed as UTF-8 bytes)."),
]
NonceOpt = Annotated[
    str,
    typer.Option("--nonce", help="Nanosecond nonce as a decimal string."),
]
SenderOpt = Annotated[str, typer.Option("--sender", help="Sender hotkey SS58 address.")]
ReceiverOpt = Annotated[
    str | None,
    typer.Option("--receiver", help="Receiver hotkey SS58, or omit for an unbound request."),
]
SchemeOpt = Annotated[
    str,
    typer.Option("--scheme", help="Crypto scheme: sr25519, ed25519, hashed, hashed-ed25519."),
]
GoldenSchemeOpt = Annotated[
    str,
    typer.Option("--scheme", help="Golden vector scheme: sr25519 or ed25519."),
]


def render_payload(request: AuthInput, *, console: Console) -> None:
    """Render the payload, body hash, shape check, and golden-vector result."""
    shape = check_shape(request)
    payload = shape.payload.decode("utf-8")

    console.print("[bold]btauth/1 canonical payload[/bold]")
    for index, line in enumerate(payload.split("\n"), start=1):
        console.print(f"  {index}. {line}", markup=False, emoji=False, soft_wrap=True)
    console.print("[dim]no trailing newline · lowercase hex body hash[/dim]")
    console.print(f"Body SHA-256: [cyan]{shape.body_sha256}[/cyan]")
    if shape.valid:
        console.print("[green]Shape: valid[/green]")
    else:
        console.print("[red]Shape: invalid[/red]")
        for issue in shape.issues:
            console.print(f"  - {issue.field}: {issue.problem}", markup=False)
    golden_label = "[green]yes[/green]" if matches_golden(request) else "[yellow]no[/yellow]"
    console.print(f"Golden vector match: {golden_label}")
    console.print(
        "[dim]Payload inspector only. Signature verification requires "
        "bt.http_auth.verify with trusted sender keys.[/dim]"
    )


def register(app: typer.Typer) -> None:
    """Register the btauth subcommands on the Typer app."""
    btauth_app = typer.Typer(
        name="btauth",
        help="Inspect Bittensor v11 btauth/1 signed-request payloads.",
        no_args_is_help=True,
    )

    @btauth_app.command(name="payload")
    def payload(
        sender: SenderOpt,
        method: MethodOpt = "POST",
        target: TargetOpt = "/generate?stream=false",
        body: BodyOpt = '{"prompt": "hello"}',
        nonce: NonceOpt = "1752076800000000000",
        receiver: ReceiverOpt = None,
        scheme: SchemeOpt = "sr25519",
        json_output: JsonFlag = False,
    ) -> None:
        """Build and check a btauth/1 payload from request parts."""
        request = AuthInput(
            method=method,
            target=target,
            body=body.encode("utf-8"),
            nonce=nonce,
            sender=sender,
            receiver=receiver,
            scheme=scheme,
        )
        console = Console()
        if json_output:
            shape = check_shape(request)
            console.print_json(
                json.dumps(
                    {**shape.as_dict(), "golden_match": matches_golden(request)},
                    indent=2,
                )
            )
        else:
            render_payload(request, console=console)

    @btauth_app.command(name="golden")
    def golden(scheme: GoldenSchemeOpt = "sr25519", json_output: JsonFlag = False) -> None:
        """Print the official golden test vector payload and body hash."""
        if scheme not in {"sr25519", "ed25519"}:
            raise typer.BadParameter("scheme must be sr25519 or ed25519")
        request = golden_request(scheme)
        console = Console()
        if json_output:
            shape = check_shape(request)
            console.print_json(
                json.dumps(
                    {
                        **shape.as_dict(),
                        "golden": get_golden_vector(),
                        "golden_match": matches_golden(request),
                    },
                    indent=2,
                )
            )
        else:
            render_payload(request, console=console)

    probe.register(btauth_app)
    app.add_typer(btauth_app)


__all__ = ["register", "render_payload"]
