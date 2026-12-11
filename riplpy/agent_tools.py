"""Provider-neutral tool definitions for the experimental RIPLpy query API."""

from copy import deepcopy
from inspect import signature
import json

from .library import QueryError, RiplLibrary


_DATASET = {'type': 'string', 'description': 'Canonical dataset ID from list_datasets.'}
_Z = {'type': 'integer', 'minimum': 0, 'maximum': 118}
_A = {'type': 'integer', 'minimum': 0, 'description': 'Mass number. Use 0 for natural composition.'}
_FIELDS = {'type': 'array', 'items': {'type': 'string'}}
_LIMIT = {'type': 'integer', 'minimum': 1, 'maximum': 500}
_QUERY = {
    'Z': _Z, 'A': _A, 'identifier': {'type': 'integer'},
    'fields': _FIELDS, 'limit': _LIMIT, 'offset': {'type': 'integer', 'minimum': 0},
    'all_fits': {'type': 'boolean'},
    'energy': {'type': 'array', 'items': {'type': 'number'}, 'minItems': 2, 'maxItems': 2,
               'description': 'Inclusive excitation energy bounds in MeV for supported tables.'},
    'parity': {'type': 'string', 'enum': ['positive', 'negative']},
    'spin': {'type': 'string', 'pattern': r'^\d+(?:/2)?$',
             'description': 'A tabulated spin, e.g. 2 or 3/2.'},
    'expected_sha256': {'type': 'string', 'pattern': '^[0-9a-f]{64}$',
                        'description': 'Require the source checksum from an earlier result.'},
}


class RiplTools:
    """Read-only agent tools bound to a library selected by the application."""

    def __init__(self, library: RiplLibrary):
        self.library = library
        self._handlers = {
            'list_datasets': library.list_datasets,
            'describe_dataset': library.describe_dataset,
            'get_records': library.get_records,
            'query_records': library.query,
        }

    @staticmethod
    def definitions():
        """Return portable tool names, descriptions and JSON parameter schemas."""
        tools = (
            ('list_datasets', 'Discover datasets and their availability for the configured release.',
             {'section': {'type': 'string'}}, []),
            ('describe_dataset', 'Inspect a dataset schema, units and source availability.',
             {'dataset': _DATASET}, ['dataset']),
            ('get_records', 'Look up a batch of nuclides and report failures per nuclide.',
             {'dataset': _DATASET, 'fields': _FIELDS, 'limit': _LIMIT,
              'all_fits': {'type': 'boolean'},
              'nuclides': {'type': 'array', 'minItems': 1, 'maxItems': 50, 'items': {
                  'type': 'object', 'properties': {'Z': _Z, 'A': _A},
                  'required': ['Z', 'A'], 'additionalProperties': False,
              }}}, ['dataset', 'nuclides']),
            ('query_records', 'Query a page of RIPL records with provenance.',
             {'dataset': _DATASET, **_QUERY}, ['dataset']),
        )
        return deepcopy([
            {'name': name, 'description': description, 'parameters': {
                'type': 'object', 'properties': properties, 'required': required,
                'additionalProperties': False,
            }}
            for name, description, properties, required in tools
        ])

    def call(self, name: str, arguments: dict):
        """Dispatch a tool call and return an object containing a result or error."""
        handler = self._handlers.get(name) if isinstance(name, str) else None
        if handler is None:
            return {'error': {'code': 'unknown_tool', 'message': f'Unknown tool: {name}'}}
        try:
            bound = signature(handler).bind(**arguments)
        except TypeError as exc:
            return {'error': {'code': 'invalid_arguments', 'message': str(exc)}}
        try:
            result = {'result': handler(*bound.args, **bound.kwargs)}
        except QueryError as exc:
            return {'error': {'code': exc.code, 'message': str(exc)}}
        try:
            size = len(json.dumps(result, allow_nan=False).encode('utf-8'))
        except ValueError:
            return {'error': {'code': 'invalid_source_value',
                              'message': 'Source contains a value that cannot be represented in JSON.'}}
        if size > 262144:
            return {'error': {'code': 'result_too_large',
                              'message': 'Request fewer records, fields, or a narrower energy slice.'}}
        return result
