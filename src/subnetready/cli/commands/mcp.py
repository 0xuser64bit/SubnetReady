"""``subnetready mcp`` — serve the checker to coding agents over stdio."""

import json
import sys
from pathlib import Path
from typing import Annotated, TextIO

import typer

from subnetready.domain.mcp import McpServer, PathScanner
from subnetready.domain.models import ScanResult
from subnetready.infrastructure.scan import scan_path

RootOpt = Annotated[
    Path,
    typer.Option(
        "--root",
        help="Only scan projects inside this directory (defaults to the current one).",
        exists=True,
        file_okay=False,
    ),
]


def confined_scanner(root: Path) -> PathScanner:
    """Return a scanner that refuses any path outside ``root``, links included."""
    root = root.resolve()

    def scan(path: Path) -> ScanResult:
        target = (root / path).resolve()
        if not target.is_relative_to(root):
            msg = f"{path} is outside {root}; start the server with --root to allow it"
            raise ValueError(msg)
        return scan_path(target)

    return scan


def serve(reader: TextIO, writer: TextIO, root: Path) -> None:
    """Exchange newline-delimited JSON-RPC messages until the input closes."""
    server = McpServer(confined_scanner(root))
    for line in reader:
        if not line.strip():
            continue
        try:
            message: object = json.loads(line)
        except (ValueError, RecursionError):
            response = {
                "jsonrpc": "2.0",
                "id": None,
                "error": {"code": -32700, "message": "Parse error"},
            }
        else:
            answer = server.handle(message)
            if answer is None:
                continue
            response = answer
        writer.write(json.dumps(response, separators=(",", ":")) + "\n")
        writer.flush()


def register(app: typer.Typer) -> None:
    """Register the mcp command on the Typer app."""

    @app.command(name="mcp")
    def mcp(root: RootOpt = Path(".")) -> None:
        """Run a read-only MCP server on stdio, for Claude Code, Cursor and others."""
        serve(sys.stdin, sys.stdout, root)


__all__ = ["confined_scanner", "register", "serve"]
