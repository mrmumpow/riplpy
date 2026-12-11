"""Check that the CLI and agent adapters agree with the Python API."""

import json

from riplpy.agent_tools import RiplTools
from riplpy.cli import main
from tests.test_library import libraries


def test_agent_and_cli_match_python_query(libraries, capsys):
    old, _ = libraries
    arguments = {'dataset': 'resonances.swave', 'Z': 13, 'A': 27}
    expected = old.query(**arguments)
    tools = RiplTools(old)
    assert tools.call('query_records', arguments) == {'result': expected}
    assert main(['--path', str(old.path), 'query', arguments['dataset'],
                 '--z', '13', '--a', '27']) == 0
    assert json.loads(capsys.readouterr().out) == expected
    batch = tools.call('get_records', {
        'dataset': 'resonances.swave', 'nuclides': [{'Z': 13, 'A': 27}, {'Z': 13, 'A': 28}],
    })['result']
    assert batch[0]['result'] == expected
    assert batch[1]['error']['code'] == 'record_not_found'


def test_mcp_stdio_matches_python_query(libraries):
    import asyncio
    import os
    import sys

    import pytest

    mcp = pytest.importorskip('mcp')
    from mcp.client.stdio import stdio_client

    old, _ = libraries
    args = {'dataset': 'resonances.swave', 'Z': 13, 'A': 27}
    expected = old.query(**args)

    async def request():
        server = mcp.StdioServerParameters(
            command=sys.executable,
            args=['-m', 'riplpy.mcp_server', '--path', str(old.path)],
            env={**os.environ, 'RIPL_LOCATION': str(old.path)},
        )
        async with stdio_client(server) as (reader, writer):
            async with mcp.ClientSession(reader, writer) as client:
                await client.initialize()
                tools = await client.list_tools()
                assert {tool.name for tool in tools.tools} == {
                    'list_datasets', 'describe_dataset', 'get_records', 'query_records',
                }
                page = await client.call_tool('query_records', args)
                assert not page.isError
                assert page.structuredContent == {'result': expected}
                missing = await client.call_tool('query_records', {**args, 'A': 28})
                assert missing.isError
                assert missing.structuredContent['error']['code'] == 'record_not_found'

    asyncio.run(asyncio.wait_for(request(), timeout=15))


def test_cli_jsonl_streams_records_and_provenance(libraries, capsys):
    old, _ = libraries
    file = old.path / 'resonances/resonances0.dat'
    with file.open('a') as source:
        source.write(
            ' 15 P   31  0.5   7.937  5.00E+01  1.20E+01   0.42  0.20  2000  400  08M\n'
        )
    assert main(['--path', str(old.path), 'query', 'resonances.swave',
                 '--jsonl', '--limit', '1']) == 0
    lines = [json.loads(line) for line in capsys.readouterr().out.splitlines()]
    assert [line['record']['n']['A'] for line in lines] == [27, 31]
    assert lines[0]['source'] == lines[1]['source']
