"""Command-line entry points for library discovery and queries."""

import argparse
import json
import sys

from . import __version__, config
from .agent_tools import RiplTools
from .library import QueryError, RiplLibrary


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
    commands.add_parser('tool-schemas', help='Emit function-calling schemas without opening data')
    args = vars(parser.parse_args(argv))
    command, path, release = (args.pop(name) for name in ('command', 'path', 'release'))
    try:
        if command == 'tool-schemas':
            result = RiplTools.definitions()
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
            elif args.pop('jsonl'):
                for page in library.iter_pages(**args):
                    for record in page['records']:
                        print(json.dumps({
                            'schema_version': page['schema_version'],
                            'record': record, 'source': page['source'], 'units': page['units'],
                        }, allow_nan=False))
                return 0
            else:
                result = library.query(**args)
        print(json.dumps(result, allow_nan=False))
        return 0
    except QueryError as exc:
        print(json.dumps({'error': {'code': exc.code, 'message': str(exc)}}), file=sys.stderr)
        return 1


if __name__ == '__main__':
    raise SystemExit(main())
