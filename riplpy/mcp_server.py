"""Experimental local stdio MCP adapter for the shared RIPLpy agent tools."""

import argparse
import asyncio
import json

from . import __version__, config
from .agent_tools import RiplTools
from .library import QueryError, RiplLibrary


def create_server(library: RiplLibrary):
    """Create a read-only server for one explicitly configured library."""
    from mcp.server import Server
    from mcp.types import CallToolResult, TextContent, Tool, ToolAnnotations

    tools = RiplTools(library)
    server = Server('riplpy-preview', version=__version__)

    @server.list_tools()
    async def list_tools():
        return [
            Tool(name=tool['name'], description=tool['description'],
                 inputSchema=tool['parameters'],
                 annotations=ToolAnnotations(readOnlyHint=True, openWorldHint=False))
            for tool in tools.definitions()
        ]

    @server.call_tool()
    async def call_tool(name, arguments):
        result = await asyncio.to_thread(tools.call, name, arguments)
        return CallToolResult(
            content=[TextContent(type='text', text=json.dumps(result, allow_nan=False))],
            structuredContent=result,
            isError='error' in result,
        )

    return server


async def _serve(library):
    from mcp.server.stdio import stdio_server

    server = create_server(library)
    async with stdio_server() as (reader, writer):
        await server.run(reader, writer, server.create_initialization_options())


def main(argv=None):
    parser = argparse.ArgumentParser(prog='riplpy-mcp')
    parser.add_argument('--path', help='RIPL installation directory')
    parser.add_argument('--release', choices=('auto', 'ripl3', 'ripl4'), default='auto')
    args = parser.parse_args(argv)
    try:
        import mcp  # noqa: F401
    except ImportError:
        parser.error('Install riplpy[mcp] to use the MCP preview.')
    path = args.path or config.get_path()
    if not path:
        parser.error('Set --path or RIPL_LOCATION.')
    try:
        library = RiplLibrary.open(path, version=args.release)
    except QueryError as exc:
        parser.error(str(exc))
    asyncio.run(_serve(library))


if __name__ == '__main__':
    main()
