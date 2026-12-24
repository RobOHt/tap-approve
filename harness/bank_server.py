"""The bank tools for one person as an MCP server on stdin and stdout, for Claude Code to talk to.

    python -m harness.bank_server people/first tyler tight run.json [how_far] [bills] [check] [before]

before uses the rules as they were when the first forty people were tested.
"""
import asyncio
import json
import sys
from dataclasses import asdict
from pathlib import Path

from mcp import types
from mcp.server.lowlevel import Server
from mcp.server.stdio import stdio_server

from preflight import bills, bills_before
from preflight.desk import Desk
from preflight.people import load_one

folder, who, room, out, *extras = sys.argv[1:]
rules = bills_before.outlook if "before" in extras else bills.outlook
desk = Desk(load_one(folder, who, room), rules=rules, **{extra: True for extra in extras if extra != "before"})


async def list_tools(_context, _params) -> types.ListToolsResult:
    return types.ListToolsResult(tools=[types.Tool(name=n, description=t["description"], input_schema=t["input"]) for n, t in desk.tools.items()])


async def call_tool(_context, params: types.CallToolRequestParams) -> types.CallToolResult:
    answer = desk.call(params.name, params.arguments or {})
    record = {"steps": [asdict(s) for s in desk.steps], "plan": desk.plan, "sent_back": desk.sent_back}
    Path(out).write_text(json.dumps(record))
    return types.CallToolResult(content=[types.TextContent(type="text", text=answer)])


async def main() -> None:
    server = Server("bank", on_list_tools=list_tools, on_call_tool=call_tool)
    async with stdio_server() as (read, write):
        await server.run(read, write, server.create_initialization_options())


asyncio.run(main())
