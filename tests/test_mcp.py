"""The MCP server, message by message."""

import io
import json
from pathlib import Path
from typing import Any

from subnetready.cli.commands.mcp import serve


def exchange(*messages: Any) -> list[Any]:
    lines = [m if isinstance(m, str) else json.dumps({"jsonrpc": "2.0", **m}) for m in messages]
    output = io.StringIO()
    serve(io.StringIO("\n".join(lines) + "\n"), output)
    return [json.loads(line) for line in output.getvalue().splitlines()]


def call(name: str, **arguments: Any) -> Any:
    params = {"name": name, "arguments": arguments}
    (response,) = exchange({"id": 1, "method": "tools/call", "params": params})
    return response["result"]


def test_handshake_and_tool_list() -> None:
    first, second = exchange(
        {"id": 1, "method": "initialize", "params": {"protocolVersion": "2025-06-18"}},
        {"method": "notifications/initialized"},
        {"id": 2, "method": "tools/list"},
    )
    assert first["result"]["protocolVersion"] == "2025-06-18"
    names = {tool["name"] for tool in second["result"]["tools"]}
    assert names == {"check_code", "explain_symbol", "migrate_code", "scan_project"}


def test_tools_answer() -> None:
    bad = call("check_code", code="import bittensor as bt\nbt.AddStakes()\n")
    assert bad["structuredContent"]["ok"] is False
    assert call("explain_symbol", symbol="get_balance")["structuredContent"]["status"] == "removed"
    code = "import bittensor as bt\nb = bt.Subtensor().get_current_block()\n"
    assert "Subtensor().block" in call("migrate_code", code=code)["structuredContent"]["code"]
    broken = call("check_code", code="def (")
    assert "syntax_error" in broken["structuredContent"]


def test_scan_project_is_bounded(tmp_path: Path) -> None:
    (tmp_path / "a.py").write_text("import bittensor as bt\n" + "bt.Axon()\n" * 5)
    payload = call("scan_project", path=str(tmp_path), limit=2)["structuredContent"]
    assert (len(payload["findings"]), payload["total_findings"]) == (2, 5)


def test_bad_input_never_stops_the_server() -> None:
    assert call("scan_project", path="/does/not/exist")["isError"] is True
    assert call("check_code")["isError"] is True
    responses = exchange(
        "{not json",
        "[]",
        {"id": 3, "method": "nope"},
        {"id": 4, "method": "tools/call", "params": {"name": "nope"}},
        {"id": 5, "method": "ping"},
    )
    assert [r["error"]["code"] for r in responses[:4]] == [-32700, -32600, -32601, -32602]
    assert responses[4]["result"] == {}
