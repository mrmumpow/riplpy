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
                 '--nuclide', '27-Al']) == 0
    assert json.loads(capsys.readouterr().out) == expected
    batch = tools.call('get_records', {
        'dataset': 'resonances.swave', 'nuclides': [{'sym': 'Al', 'N': 14}, ['Al', 28]],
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
                    'compare_records',
                }
                resources = await client.list_resources()
                assert 'riplpy://catalog/schema' in {str(item.uri) for item in resources.resources}
                contents = await client.read_resource('riplpy://catalog/schema')
                assert json.loads(contents.contents[0].text)['schema_version'] == '1.0'
                page = await client.call_tool('query_records', {
                    'dataset': args['dataset'], 'nuclide': {'Z': 13, 'N': 14},
                })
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


def test_python_function_tool_and_cli_compare_same_sources(libraries, capsys, tmp_path):
    old, modern = libraries
    from riplpy.resonances import swave

    db = swave.load(file_path=str(old.path / 'resonances/resonances0.dat'))
    db.save(str(modern.path / 'resonances/resonances_L0.dat'))
    name = 'resonances.swave'
    expected = old.compare_records(name, name, Z=13, A=27, other=modern)
    result = RiplTools(old, additional_libraries={'modern': modern}).call('compare_records', {
        'dataset': name, 'other_dataset': name, 'Z': 13, 'A': 27, 'other_library': 'modern',
    })
    assert result == {'result': expected}
    assert [expected[side]['source']['release'] for side in ('left', 'right')] == ['ripl3', 'ripl4']
    assert main(['--path', str(old.path), 'compare', name, name,
                 '--other-path', str(modern.path), '--z', '13', '--a', '27']) == 0
    assert json.loads(capsys.readouterr().out) == expected
    manifest_path = tmp_path / 'manifest.json'
    manifest_path.write_text(json.dumps(expected['right']['manifest']))
    assert main(['--path', str(modern.path), 'replay', str(manifest_path)]) == 0
    assert json.loads(capsys.readouterr().out) == expected['right']


def test_offline_catalog_and_skill_need_no_installation(capsys):
    assert main(['schema']) == 0
    catalog = json.loads(capsys.readouterr().out)
    assert catalog['schema_version'] == '1.0'
    assert 'status' not in catalog['datasets'][0]
    assert main(['skill']) == 0
    assert 'name: ripl-research' in capsys.readouterr().out


def test_mcp_stdio_supports_independent_json_rpc_client(libraries):
    import asyncio
    import os
    import sys

    import pytest

    pytest.importorskip('mcp')
    old, _ = libraries

    async def check():
        proc = await asyncio.create_subprocess_exec(
            sys.executable, '-m', 'riplpy.mcp_server', '--path', str(old.path),
            env={**os.environ, 'RIPL_LOCATION': str(old.path)},
            stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE,
        )

        async def send(message):
            proc.stdin.write(json.dumps({'jsonrpc': '2.0', **message}).encode() + b'\n')
            await proc.stdin.drain()

        async def request(id_, method, params):
            await send({'id': id_, 'method': method, 'params': params})
            response = json.loads(await proc.stdout.readline())
            assert response['id'] == id_ and 'error' not in response
            return response['result']

        try:
            await request(1, 'initialize', {'protocolVersion': '2025-11-25',
                                           'capabilities': {},
                                           'clientInfo': {'name': 'raw-client', 'version': '1'}})
            await send({'method': 'notifications/initialized'})
            result = await request(2, 'tools/call', {
                'name': 'query_records',
                'arguments': {'dataset': 'resonances.swave', 'Z': 13, 'A': 27},
            })
            assert result['structuredContent']['result'] == old.query('resonances.swave', Z=13, A=27)
            invalid = await request(3, 'tools/call', {
                'name': 'query_records', 'arguments': {'dataset': 'resonances.swave', 'path': '/'},
            })
            assert invalid['isError']
            assert invalid['structuredContent']['error']['code'] == 'invalid_arguments'
        finally:
            proc.stdin.close()
            await proc.wait()

    asyncio.run(asyncio.wait_for(check(), timeout=15))


def test_provider_tool_schemas_share_the_same_inputs():
    portable = RiplTools.definitions()
    openai = RiplTools.definitions('openai')
    anthropic = RiplTools.definitions('anthropic')
    assert len(portable) == len(openai) == len(anthropic)
    for base, oai, ant in zip(portable, openai, anthropic, strict=True):
        assert base['name'] == oai['name'] == ant['name']
        assert base['parameters'] == oai['parameters'] == ant['input_schema']
        assert oai['type'] == 'function' and oai['strict'] is False
