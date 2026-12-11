"""Local stdio MCP adapter for the shared RIPLpy agent tools."""

import argparse
import asyncio
import json

from . import __version__, config
from .agent_tools import RiplTools
from .library import QueryError, RiplLibrary, dataset_catalog


def create_server(library: RiplLibrary, *, additional_libraries=None):
    """Create a read-only server for one explicitly configured library."""
    from mcp.server import Server
    from mcp.types import CallToolResult, Resource, TextContent, Tool, ToolAnnotations

    tools = RiplTools(library, additional_libraries=additional_libraries)
    server = Server('riplpy', version=__version__)

    resources = {
        'riplpy://catalog/schema': ('Dataset schemas and release coverage', dataset_catalog),
        'riplpy://catalog/installation': (
            'Dataset availability in this installation',
            lambda: {'release': library.release, 'datasets': library.list_datasets()},
        ),
        'riplpy://catalog/libraries': (
            'Names and releases available for comparison',
            lambda: {'libraries': {'default': library.release, **{
                name: other.release for name, other in (additional_libraries or {}).items()
            }}},
        ),
    }

    @server.list_resources()
    async def list_resources():
        return [Resource(uri=uri, name=name, mimeType='application/json')
                for uri, (name, _) in resources.items()]

    @server.read_resource()
    async def read_resource(uri):
        try:
            _, get = resources[str(uri)]
        except KeyError:
            raise ValueError('Unknown RIPLpy resource.') from None
        return json.dumps(await asyncio.to_thread(get), allow_nan=False)

    @server.list_tools()
    async def list_tools():
        return [
            Tool(name=tool['name'], description=tool['description'],
                 inputSchema=tool['parameters'],
                 outputSchema={'type': 'object', 'required': ['result'],
                               'properties': {'result': {}}, 'additionalProperties': False},
                 annotations=ToolAnnotations(readOnlyHint=True, openWorldHint=False))
            for tool in tools.definitions()
        ]

    @server.call_tool(validate_input=False)
    async def call_tool(name, arguments):
        result = await asyncio.to_thread(tools.call, name, arguments)
        return CallToolResult(
            content=[TextContent(type='text', text=json.dumps(result, allow_nan=False))],
            structuredContent=result,
            isError='error' in result,
        )

    return server


async def _serve(library, additional_libraries):
    from mcp.server.stdio import stdio_server

    server = create_server(library, additional_libraries=additional_libraries)
    async with stdio_server() as (reader, writer):
        await server.run(reader, writer, server.create_initialization_options())


def main(argv=None):
    parser = argparse.ArgumentParser(prog='riplpy-mcp')
    parser.add_argument('--path', help='RIPL installation directory')
    parser.add_argument('--release', choices=('auto', 'ripl3', 'ripl4'), default='auto')
    parser.add_argument('--library', action='append', default=[], metavar='NAME=PATH',
                        help='Configure a named installation for cross-release comparisons')
    args = parser.parse_args(argv)
    try:
        import mcp  # noqa: F401
    except ImportError:
        parser.error('Install riplpy[mcp] to use the MCP server.')
    path = args.path or config.get_path()
    if not path:
        parser.error('Set --path or RIPL_LOCATION.')
    try:
        library = RiplLibrary.open(path, version=args.release)
        additional = {}
        for item in args.library:
            name, separator, directory = item.partition('=')
            if not separator or not name.strip() or not directory or name == 'default' or name in additional:
                parser.error('Use unique --library NAME=PATH entries. The default name is reserved.')
            additional[name] = RiplLibrary.open(directory)
    except QueryError as exc:
        parser.error(str(exc))
    asyncio.run(_serve(library, additional))


if __name__ == '__main__':
    main()
