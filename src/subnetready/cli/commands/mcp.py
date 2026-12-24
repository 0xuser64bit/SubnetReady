"""``subnetready mcp`` — serve the checker to coding agents over stdio."""

import json
import sys
from typing import TextIO

import typer

from subnetready.domain.mcp import McpServer
from subnetready.infrastructure.scan import scan_path


def serve(reader: TextIO, writer: TextIO) -> None:
    """Exchange newline-delimited JSON-RPC messages until the input closes."""
    server = McpServer(scan_path)
    for line in reader:
        if not line.strip():
            continue
        try:
            message: object = json.loads(line)
        except ValueError:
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
    def mcp() -> None:
        """Run a read-only MCP server on stdio, for Claude Code, Cursor and others."""
        serve(sys.stdin, sys.stdout)


__all__ = ["register", "serve"]
