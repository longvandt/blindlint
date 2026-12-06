"""`blindlint mcp`: the stdio MCP server, the Claude Code plugin and the Gemini CLI extension."""

import json
import re
import subprocess
import sys
from pathlib import Path

import pytest

from blindlint import mcp_server

try:
    import tomllib
except ModuleNotFoundError:  # Python 3.10
    import tomli as tomllib

ROOT = Path(__file__).resolve().parent.parent
LEAKY = ROOT / "examples" / "leaky-paper.pdf"
TEX = r"""\documentclass{article}
\begin{document}
\author{Jane Doe}
Code: https://github.com/janedoe/project. As we showed in our previous work [3], it works.
\end{document}
"""


def rpc(*messages: dict) -> list[dict]:
    """Run `blindlint mcp` as a client would: one JSON message per line in, one per line out."""
    stdin = "".join(json.dumps(m) + "\n" for m in messages)
    run = subprocess.run(
        [sys.executable, "-m", "blindlint", "mcp"], input=stdin, capture_output=True, text=True, timeout=120, check=True
    )
    return [json.loads(line) for line in run.stdout.splitlines()]


def call(name: str, arguments: dict) -> dict:
    reply = mcp_server.handle(
        {"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": name, "arguments": arguments}}
    )
    return reply["result"]


def test_handshake_and_tool_list_over_stdio():
    init = {"protocolVersion": "2025-06-18", "capabilities": {}, "clientInfo": {"name": "test", "version": "0"}}
    out = rpc(
        {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": init},
        {"jsonrpc": "2.0", "method": "notifications/initialized"},
        {"jsonrpc": "2.0", "id": 2, "method": "tools/list"},
        {"jsonrpc": "2.0", "id": 3, "method": "ping"},
        {"jsonrpc": "2.0", "id": 4, "method": "resources/list"},
    )
    assert [m["id"] for m in out] == [1, 2, 3, 4]  # the notification gets no answer
    assert out[0]["result"]["protocolVersion"] == "2025-06-18"
    assert out[0]["result"]["serverInfo"]["name"] == "blindlint"
    assert out[0]["result"]["capabilities"] == {"tools": {"listChanged": False}}
    names = [t["name"] for t in out[1]["result"]["tools"]]
    assert names == ["check_paper", "check_latex", "find_venue", "list_rules", "notation_table"]
    assert out[2]["result"] == {}
    assert out[3]["error"]["code"] == -32601


def test_unknown_protocol_version_gets_the_newest():
    reply = mcp_server.handle({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "1999-01-01"}})
    assert reply["result"]["protocolVersion"] == mcp_server.PROTOCOL_VERSIONS[-1]


def test_bad_json_and_stdout_kept_clean():
    out = rpc({"jsonrpc": "2.0", "id": 1, "method": "ping"})
    assert out == [{"jsonrpc": "2.0", "id": 1, "result": {}}]
    run = subprocess.run(
        [sys.executable, "-m", "blindlint", "mcp"], input="{not json\n", capture_output=True, text=True, timeout=60
    )
    assert json.loads(run.stdout)["error"]["code"] == -32700


def test_tool_schemas_are_valid():
    jsonschema = pytest.importorskip("jsonschema")
    for tool in mcp_server.TOOLS:
        jsonschema.Draft202012Validator.check_schema(tool["inputSchema"])
        assert tool["inputSchema"]["type"] == "object"
        assert tool["name"] in mcp_server.HANDLERS


def test_check_paper_finds_the_leaks():
    result = call("check_paper", {"path": str(LEAKY), "venue": "iclr", "identity": ["Jane Doe"]})
    assert result["isError"] is False
    text = result["content"][0]["text"]
    assert text.startswith("# Submission readiness report")
    for rule in ("ANON001", "ANON007", "PAGE001"):
        assert rule in text
    assert "Notes for the assistant" in text and "online=true" in text


def test_check_paper_json_matches_the_command_line():
    result = call("check_paper", {"path": str(LEAKY), "venue": "iclr", "format": "json"})
    data = json.loads(result["content"][0]["text"])
    cli = subprocess.run(
        [sys.executable, "-m", "blindlint", "check", str(LEAKY), "--venue", "iclr", "--format", "json", "--show-info"],
        capture_output=True,
        text=True,
        check=False,
    )
    cli_rules = sorted(f["rule"] for f in json.loads(cli.stdout)["files"][str(LEAKY)])
    assert sorted(f["rule"] for f in data["findings"]) == cli_rules
    assert data["venue"].startswith("ICLR")


def test_check_latex_from_text():
    result = call("check_latex", {"tex": TEX, "identity": ["Jane Doe"], "format": "json"})
    data = json.loads(result["content"][0]["text"])
    rules = {f["rule"] for f in data["findings"]}
    assert {"ANON003", "ANON004", "ANON007"} <= rules
    assert data["file"] == "main.tex"
    assert all("blindlint-mcp-" not in f["location"] for f in data["findings"])


@pytest.mark.parametrize(
    "arguments, message",
    [
        ({"path": "paper.pdf"}, "absolute path"),
        ({"path": "/no/such/paper.pdf"}, "no such file"),
        ({"path": str(LEAKY), "venue": "not-a-venue"}, "find_venue"),
        ({}, "path is required"),
    ],
)
def test_check_paper_errors_are_tool_errors(arguments, message):
    result = call("check_paper", arguments)
    assert result["isError"] is True
    assert message in result["content"][0]["text"]


def test_unknown_tool_is_a_protocol_error():
    reply = mcp_server.handle({"jsonrpc": "2.0", "id": 7, "method": "tools/call", "params": {"name": "nope"}})
    assert reply["error"]["code"] == -32602


def test_find_venue_rules_and_notation(tmp_path):
    venues = json.loads(call("find_venue", {"query": "neurips"})["content"][0]["text"])
    assert venues[0]["key"] == "neurips" and venues[0]["status"]
    assert call("find_venue", {"field": "nope"})["isError"] is True
    assert "ANON001" in call("list_rules", {})["content"][0]["text"]
    tex = tmp_path / "main.tex"
    tex.write_text("\\documentclass{article}\\begin{document}Let $\\theta$ denote the model parameters.\\end{document}")
    table = call("notation_table", {"path": str(tex)})["content"][0]["text"]
    assert "theta" in table


def test_official_sdk_client_can_use_the_server():
    """The reference MCP client (optional dependency) connects, lists the tools and runs a check."""
    pytest.importorskip("mcp")
    anyio = pytest.importorskip("anyio")
    from mcp.client.session import ClientSession
    from mcp.client.stdio import StdioServerParameters, stdio_client

    async def go():
        params = StdioServerParameters(command=sys.executable, args=["-m", "blindlint", "mcp"])
        async with stdio_client(params) as (r, w), ClientSession(r, w) as session:
            await session.initialize()
            tools = await session.list_tools()
            res = await session.call_tool("check_latex", {"tex": TEX, "identity": ["Jane Doe"]})
            return [t.name for t in tools.tools], res

    names, res = anyio.run(go)
    assert "check_paper" in names
    assert not getattr(res, "is_error", getattr(res, "isError", None))
    assert "ANON007" in res.content[0].text


# ---- plugin and extension files ----------------------------------------------------------------------------


def test_claude_plugin_files():
    market = json.loads((ROOT / ".claude-plugin" / "marketplace.json").read_text())
    entry = market["plugins"][0]
    plugin_dir = ROOT / entry["source"]
    manifest = json.loads((plugin_dir / ".claude-plugin" / "plugin.json").read_text())
    assert entry["name"] == manifest["name"] == "blindlint"
    server = json.loads((plugin_dir / ".mcp.json").read_text())["mcpServers"]["blindlint"]
    assert server["args"][-2:] == ["blindlint", "mcp"]
    skill = (plugin_dir / "skills" / "check-paper" / "SKILL.md").read_text()
    front = re.match(r"---\nname: (.+)\ndescription: (.+)\n---\n", skill)
    assert front and front.group(1) == "check-paper" and len(front.group(2)) < 1024
    for tool in ("check_paper", "check_latex", "find_venue"):
        assert tool in skill


def test_gemini_extension_matches_the_package():
    ext = json.loads((ROOT / "gemini-extension.json").read_text())
    version = tomllib.loads((ROOT / "pyproject.toml").read_text())["project"]["version"]
    assert ext["version"] == version
    assert (ROOT / ext["contextFileName"]).is_file()
    plugin = json.loads((ROOT / "plugins" / "blindlint" / ".mcp.json").read_text())
    assert ext["mcpServers"] == plugin["mcpServers"]
