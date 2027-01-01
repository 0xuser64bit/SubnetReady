"""Model Context Protocol message handling, without any I/O.

Coding agents learned Bittensor from v10 tutorials. These tools let one ask
what is real in v11 before it writes a line, and check the line afterwards.
Everything is read-only: no tool writes files, opens wallets, or uses a network.
"""

import json
from collections.abc import Callable, Mapping
from pathlib import Path
from typing import Any

from subnetready.domain.fix import fix_content
from subnetready.domain.lookup import explain
from subnetready.domain.models import ScanResult
from subnetready.domain.pyscan import count_references, describe_error
from subnetready.domain.rules import PYTHON_SUFFIXES, scan_content
from subnetready.domain.surface import get_surface
from subnetready.domain.version import get_version

PROTOCOL_VERSIONS = ("2025-11-25", "2025-06-18", "2025-03-26", "2024-11-05")
PathScanner = Callable[[Path], ScanResult]
Json = dict[str, Any]

_CODE = {
    "code": {"type": "string", "description": "Source text to check."},
    "filename": {
        "type": "string",
        "description": "Decides how the text is read, e.g. miner.py, pyproject.toml, deploy.sh.",
        "default": "snippet.py",
    },
}


def _tool(name: str, title: str, description: str, properties: Json, required: list[str]) -> Json:
    return {
        "name": name,
        "title": title,
        "description": description,
        "inputSchema": {"type": "object", "properties": properties, "required": required},
        "annotations": {"readOnlyHint": True, "openWorldHint": False},
    }


TOOLS: tuple[Json, ...] = (
    _tool(
        "check_code",
        "Check Bittensor code",
        "Check Bittensor code against the real SDK v11: v10 leftovers, names and arguments that "
        "do not exist, invalid btcli options, unsafe btauth. Call it on every Bittensor snippet "
        "you write, before showing it.",
        _CODE,
        ["code"],
    ),
    _tool(
        "explain_symbol",
        "Look up a Bittensor symbol",
        "Say whether a Bittensor name exists in SDK v11, with its real signature, or what "
        "replaced it. Accepts bt.SetWeights, client.subnets.metagraph, get_balance, a BT_ "
        "variable, or 'btcli stake add'. Call it instead of recalling an API from memory.",
        {"symbol": {"type": "string"}},
        ["symbol"],
    ),
    _tool(
        "migrate_code",
        "Migrate Bittensor code to v11",
        "Rewrite the mechanical v10 to v11 changes in a snippet and list what still needs a "
        "decision. Returns the new text; it does not touch files.",
        _CODE,
        ["code"],
    ),
    _tool(
        "scan_project",
        "Scan a Bittensor project",
        "Scan a local file or directory and return its findings, most severe first.",
        {
            "path": {
                "type": "string",
                "description": "Project path, inside the directory the server was started for.",
            },
            "limit": {"type": "integer", "default": 50, "minimum": 1, "maximum": 500},
        },
        ["path"],
    ),
)


def check_source(code: str, source: str) -> Json:
    """Check one text and return findings, or the syntax error that prevented it."""
    try:
        findings = scan_content(code, source=source)
    except SyntaxError as error:
        return {"ok": False, "syntax_error": describe_error(error)}
    return {
        "ok": not findings,
        "sdk_version": get_surface().version,
        "references_checked": count_references(code) if source.endswith(PYTHON_SUFFIXES) else 0,
        "findings": [finding.as_dict() for finding in findings],
    }


def migrate_source(code: str, source: str) -> Json:
    """Rewrite one text and list what still needs a decision."""
    try:
        result = fix_content(code, source=source)
    except SyntaxError as error:
        return {"changed": False, "syntax_error": describe_error(error)}
    return {
        "changed": result.changed,
        "code": result.after,
        "rewrites": len(result.applied),
        "needs_decision": [finding.as_dict() for finding in result.remaining],
    }


class McpServer:
    """Answer one decoded JSON-RPC message at a time."""

    def __init__(self, scan_path: PathScanner) -> None:
        self._scan_path = scan_path

    def handle(self, message: object) -> Json | None:
        """Return the response, or ``None`` for notifications."""
        if not isinstance(message, dict) or message.get("jsonrpc") != "2.0":
            return _error(None, -32600, "Invalid Request")
        identifier = message.get("id")
        method = message.get("method")
        if identifier is None or not isinstance(method, str):
            return None
        params = message.get("params") or {}
        if not isinstance(params, dict):
            return _error(identifier, -32602, "params must be an object")
        if method == "initialize":
            return _result(identifier, self._initialize(params))
        if method == "ping":
            return _result(identifier, {})
        if method == "tools/list":
            return _result(identifier, {"tools": list(TOOLS)})
        if method == "tools/call":
            return self._call(identifier, params)
        return _error(identifier, -32601, f"Method not found: {method}")

    @staticmethod
    def _initialize(params: Mapping[str, Any]) -> Json:
        wanted = params.get("protocolVersion")
        return {
            "protocolVersion": wanted if wanted in PROTOCOL_VERSIONS else PROTOCOL_VERSIONS[0],
            "capabilities": {"tools": {}},
            "serverInfo": {"name": "subnetready", "version": get_version()},
            "instructions": (
                f"Facts about bittensor {get_surface().version}, extracted from the released "
                "package. Most Bittensor code online is v10 and no longer runs. Look symbols up "
                "with explain_symbol and pass finished code to check_code. This server never runs "
                "code. To test a scoring function, run `subnetready forge FILE` in a shell: seven "
                "forgers try to be paid by it, and --write-tests turns what worked into tests."
            ),
        }

    def _call(self, identifier: object, params: Mapping[str, Any]) -> Json:
        arguments = params.get("arguments") or {}
        tool = next((tool for tool in TOOLS if tool["name"] == params.get("name")), None)
        if tool is None or not isinstance(arguments, dict):
            return _error(identifier, -32602, f"Unknown tool: {params.get('name')}")
        if problem := _argument_problem(tool["inputSchema"], arguments):
            return _content(identifier, {"error": problem}, failed=True)
        try:
            return _content(identifier, self._run(tool["name"], arguments))
        except Exception as error:
            # One bad snippet must not end the agent's session with the server.
            message = str(error) or type(error).__name__
            return _content(identifier, {"error": message}, failed=True)

    def _run(self, name: str, arguments: Mapping[str, Any]) -> Json:
        if name == "check_code":
            return check_source(arguments["code"], _filename(arguments))
        if name == "explain_symbol":
            return explain(arguments["symbol"])
        if name == "migrate_code":
            return migrate_source(arguments["code"], _filename(arguments))
        limit = max(1, min(arguments.get("limit") or 50, 500))
        payload = self._scan_path(Path(arguments["path"]).expanduser()).as_dict()
        findings = payload["findings"]
        assert isinstance(findings, list)
        return {**payload, "findings": findings[:limit], "total_findings": len(findings)}


def _filename(arguments: Mapping[str, Any]) -> str:
    filename: str = arguments.get("filename") or "snippet.py"
    return filename


def _argument_problem(schema: Json, arguments: Mapping[str, Any]) -> str | None:
    """Compare arguments with a tool's own input schema."""
    if missing := [name for name in schema["required"] if name not in arguments]:
        return f"missing {', '.join(missing)}"
    for name, value in arguments.items():
        wanted = schema["properties"].get(name, {}).get("type")
        python_type = {"string": str, "integer": int}.get(wanted)
        if value is None and name not in schema["required"]:
            continue
        if python_type and (not isinstance(value, python_type) or isinstance(value, bool)):
            return f"{name} must be of type {wanted}"
    return None


def _result(identifier: object, result: Json) -> Json:
    return {"jsonrpc": "2.0", "id": identifier, "result": result}


def _error(identifier: object, code: int, message: str) -> Json:
    return {"jsonrpc": "2.0", "id": identifier, "error": {"code": code, "message": message}}


def _content(identifier: object, payload: Json, *, failed: bool = False) -> Json:
    return _result(
        identifier,
        {
            "content": [{"type": "text", "text": json.dumps(payload, indent=2)}],
            "structuredContent": payload,
            "isError": failed,
        },
    )


__all__ = [
    "PROTOCOL_VERSIONS",
    "TOOLS",
    "McpServer",
    "PathScanner",
    "check_source",
    "migrate_source",
]
