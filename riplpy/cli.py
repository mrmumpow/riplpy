"""Command-line entry points for library discovery and queries."""

import argparse
from importlib.resources import files
import json
from pathlib import Path
import sys

from . import __version__, config
from .agent_tools import RiplTools, TOOL_SCHEMA_FORMATS
from .library import QueryError, RiplLibrary, dataset_catalog


def _json_result(result):
    try:
        return json.dumps(result, allow_nan=False)
    except ValueError as exc:
        raise QueryError('invalid_source_value', 'Source contains a value that cannot be represented in JSON.') from exc


def main(argv=None):
    parser = argparse.ArgumentParser(prog='riplpy')
    parser.add_argument('--version', action='version', version=__version__)
    parser.add_argument('--path', help='RIPL installation directory')
    parser.add_argument('--release', choices=('auto', 'ripl3', 'ripl4'), default='auto')
    commands = parser.add_subparsers(dest='command', required=True)
    commands.add_parser('doctor', help='Check release detection and local dataset availability')
    catalog = commands.add_parser('catalog', help='List known datasets')
    catalog.add_argument('--section')
    describe = commands.add_parser('describe', help='Describe a dataset')
    describe.add_argument('dataset')
    query = commands.add_parser('query', help='Query one page of records')
    query.add_argument('dataset')
    query.add_argument('--z', type=int, dest='Z')
    query.add_argument('--a', type=int, dest='A')
    query.add_argument('--nuclide', help='Isotope name such as Ge-68 or a numeric ZA code')
    query.add_argument('--identifier', type=int)
    query.add_argument('--field', action='append', dest='fields')
    query.add_argument('--energy', type=float, nargs=2, metavar=('MIN', 'MAX'))
    query.add_argument('--parity', choices=('positive', 'negative'))
    query.add_argument('--spin', help='Source spin label, for example 2 or 3/2')
    query.add_argument('--jsonl', action='store_true', help='Stream one record with provenance per line')
    query.add_argument('--limit', type=int, default=50)
    query.add_argument('--offset', type=int, default=0)
    query.add_argument('--expected-sha256')
    query.add_argument('--primary-fit', dest='all_fits', action='store_false')
    compare = commands.add_parser('compare', help='Look up one nuclide in two datasets')
    compare.add_argument('dataset')
    compare.add_argument('other_dataset')
    compare.add_argument('--z', type=int, dest='Z')
    compare.add_argument('--a', type=int, dest='A')
    compare.add_argument('--nuclide', help='Isotope name such as Ge-68 or a numeric ZA code')
    compare.add_argument('--field', action='append', dest='fields')
    compare.add_argument('--other-field', action='append', dest='other_fields')
    compare.add_argument('--other-path')
    compare.add_argument('--other-release', choices=('auto', 'ripl3', 'ripl4'), default='auto')
    replay = commands.add_parser('replay', help='Run a saved query manifest against its original source')
    replay.add_argument('manifest', type=Path)
    commands.add_parser('schema', help='Emit the static dataset schema without opening data')
    commands.add_parser('skill', help='Print the portable Agent Skill')
    schemas = commands.add_parser('tool-schemas', help='Emit function-calling schemas without opening data')
    schemas.add_argument('--format', choices=(*TOOL_SCHEMA_FORMATS, 'contract'), default='portable')
    schemas.add_argument('--legacy-tool-names', action='store_true',
                         help='Emit the original names instead of the qualified ripl_ names')
    args = vars(parser.parse_args(argv))
    command, path, release = (args.pop(name) for name in ('command', 'path', 'release'))
    try:
        if command == 'tool-schemas':
            result = (RiplTools.contract() if args['format'] == 'contract' else
                      RiplTools.definitions(args['format'], legacy_names=args['legacy_tool_names']))
        elif command == 'schema':
            result = dataset_catalog()
        elif command == 'skill':
            print(files('riplpy').joinpath('skills/ripl-research/SKILL.md').read_text(encoding='utf-8'),
                  end='')
            return 0
        else:
            path = path or config.get_path()
            if not path:
                raise QueryError('invalid_installation', 'Set --path or RIPL_LOCATION.')
            library = RiplLibrary.open(path, version=release)
            if command == 'doctor':
                from collections import Counter

                result = {'release': library.release, 'path': str(library.path),
                          'dataset_counts': dict(Counter(
                              entry['status'] for entry in library.list_datasets()))}
            elif command == 'catalog':
                result = library.list_datasets(**args)
            elif command == 'describe':
                result = library.describe_dataset(**args)
            elif command == 'compare':
                other_path = args.pop('other_path')
                other_release = args.pop('other_release')
                other = RiplLibrary.open(other_path, other_release) if other_path else None
                result = library.compare_records(other=other, **args)
            elif command == 'replay':
                try:
                    manifest = json.loads(args['manifest'].read_text(encoding='utf-8'))
                except (OSError, ValueError) as exc:
                    raise QueryError('invalid_manifest', 'Could not read the query manifest.') from exc
                result = library.replay(manifest)
            elif args.pop('jsonl'):
                for page in library.iter_pages(**args):
                    citation = page['citation']
                    locator = citation['locator']
                    for record, record_locator in zip(page['records'], locator['records'], strict=True):
                        print(_json_result({
                            'schema_version': page['schema_version'],
                            'record': record, 'source': page['source'], 'units': page['units'],
                            'citation': {**citation, 'locator': {**locator, 'records': [record_locator]}},
                        }))
                return 0
            else:
                result = library.query(**args)
        print(_json_result(result))
        return 0
    except QueryError as exc:
        print(json.dumps({'error': {'code': exc.code, 'message': str(exc)}}), file=sys.stderr)
        return 1


if __name__ == '__main__':
    raise SystemExit(main())
