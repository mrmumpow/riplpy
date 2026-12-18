#!/usr/bin/env python3
"""Start the MCP server of an installed riplpy wheel and exchange a few messages with it.

The release workflow runs this on the wheel it has just built. A wheel whose
``riplpy-mcp`` command does not start, whose MCP extra does not install, or that
lacks a packaged resource fails here and is not published.

No RIPL data is needed. The server is started on an empty directory, where a
query has to answer with a ``missing_file`` error.

Usage: mcp_handshake.py <riplpy-mcp executable> <riplpy executable>
"""

import asyncio
import json
import subprocess
import sys
import tempfile

from jsonschema import Draft202012Validator
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client


async def exchange(server: str, data: str) -> dict:
    """Return what the server says about itself and how it answers two calls."""
    parameters = StdioServerParameters(command=server, args=["--path", data, "--release", "ripl4"])
    async with stdio_client(parameters) as (read, write), ClientSession(read, write) as client:
        info = await client.initialize()
        tools = (await client.list_tools()).tools
        contract = await client.read_resource("riplpy://tools/contract")
        skill = await client.read_resource("riplpy://skills/ripl-research")
        libraries = await client.call_tool("ripl_list_libraries", {})
        query = await client.call_tool("ripl_query_records", {"dataset": "masses.ame20", "nuclide": "Pb-208"})
        return {
            "version": info.serverInfo.version,
            "output_schemas": {tool.name: tool.outputSchema for tool in tools},
            "contract": json.loads(contract.contents[0].text),
            "skill": skill.contents[0].text,
            "libraries": libraries.structuredContent,
            "query": query.structuredContent,
            "query_failed": query.isError,
        }


def failures(seen: dict, version: str, contract: dict) -> list:
    """Compare the exchange with what the command line of the same installation prints."""
    schemas, query = seen["output_schemas"], seen["query"]
    checks = [
        (seen["version"] == version, f"the server reports version {seen['version']}, the command line {version}"),
        (sorted(schemas) == sorted(tool["name"] for tool in contract["tools"]),
         f"the server lists the tools {sorted(schemas)}"),
        (seen["contract"] == contract,
         'the contract resource differs from "riplpy tool-schemas --format contract"'),
        ("name: ripl-research" in seen["skill"], "the skill resource is not the research skill"),
        (seen["libraries"] == {"result": {"libraries": {"default": "ripl4"}}},
         f"ripl_list_libraries answered {seen['libraries']}"),
        (seen["query_failed"] and (query or {}).get("error", {}).get("code") == "missing_file",
         f"a query without data answered {query}"),
        # Some MCP clients compare every answer with the output schema, a failed call included.
        (Draft202012Validator(schemas.get("ripl_query_records") or {"not": {}}).is_valid(query),
         "the error answer does not match the output schema of ripl_query_records"),
    ]
    return [message for passed, message in checks if not passed]


def main(server: str, cli: str) -> int:
    def printed(*arguments):
        return subprocess.run([cli, *arguments], capture_output=True, text=True, check=True).stdout

    version = printed("--version").strip()
    contract = json.loads(printed("tool-schemas", "--format", "contract"))
    try:
        with tempfile.TemporaryDirectory() as data:
            seen = asyncio.run(asyncio.wait_for(exchange(server, data), timeout=60))
    except Exception as error:  # A server that does not start ends the client with a group of errors.
        print(f"MCP handshake failed: no exchange with {server}: {error!r}")
        return 1
    failed = failures(seen, version, contract)
    for message in failed:
        print(f"MCP handshake failed: {message}")
    if not failed:
        print(f"MCP handshake ok: riplpy {version}, {len(seen['output_schemas'])} tools")
    return 1 if failed else 0


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    sys.exit(main(sys.argv[1], sys.argv[2]))
