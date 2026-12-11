"""Provider-neutral tool definitions for the RIPLpy query API."""

from copy import deepcopy
from inspect import signature
import json

from .library import QueryError, RiplLibrary


_DATASET = {'type': 'string', 'description': 'Canonical dataset ID from list_datasets.'}
_Z = {'type': 'integer', 'minimum': 0, 'maximum': 118}
_A = {'type': 'integer', 'minimum': 0, 'description': 'Mass number. Use 0 for natural composition.'}
_N = {'type': 'integer', 'minimum': 0, 'description': 'Neutron number.'}
_NUCLIDE = {
    'description': ('Isotope name such as Ge-68, numeric ZA, [Z or symbol, A], '
                    'or an object specifying Z or sym and A or N.'),
    'anyOf': [
        {'type': 'string'},
        {'type': 'integer', 'minimum': 0},
        {'type': 'array', 'minItems': 2, 'maxItems': 2,
         'items': {'type': ['integer', 'string']}},
        *[
            {'type': 'object', 'properties': {element: element_schema, count: count_schema},
             'required': [element, count], 'additionalProperties': False}
            for element, element_schema in (('Z', _Z), ('sym', {'type': 'string'}))
            for count, count_schema in (('A', _A), ('N', _N))
        ],
    ],
}
_FIELDS = {'type': 'array', 'items': {'type': 'string'}}
_LIMIT = {'type': 'integer', 'minimum': 1, 'maximum': 500}
_QUERY = {
    'Z': _Z, 'A': _A, 'nuclide': _NUCLIDE, 'identifier': {'type': 'integer'},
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

    def __init__(self, library: RiplLibrary, *, additional_libraries=None):
        self.library = library
        self._libraries = {'default': library, **(additional_libraries or {})}
        if self._libraries['default'] is not library or not all(
            isinstance(name, str) and name and isinstance(value, RiplLibrary)
            for name, value in self._libraries.items()
        ):
            raise ValueError('Use named RiplLibrary instances. The default name is reserved.')
        self._handlers = {
            'list_datasets': library.list_datasets,
            'describe_dataset': library.describe_dataset,
            'get_records': library.get_records,
            'query_records': library.query,
            'compare_records': self.compare_records,
        }

    def compare_records(self, dataset, other_dataset, *, Z=None, A=None, nuclide=None,
                        other_library='default',
                        fields=None, other_fields=None, limit=50):
        """Compare against a library configured by the application."""
        library = self._libraries.get(other_library) if isinstance(other_library, str) else None
        if library is None:
            raise QueryError('unknown_library', f'Unknown configured library: {other_library}')
        return self.library.compare_records(
            dataset, other_dataset, Z=Z, A=A, nuclide=nuclide, other=library, fields=fields,
            other_fields=other_fields, limit=limit,
        )

    @staticmethod
    def definitions(provider='portable'):
        """Return portable tool names, descriptions and JSON parameter schemas."""
        tools = (
            ('list_datasets', 'Discover datasets and their availability for the configured release.',
             {'section': {'type': 'string'}}, []),
            ('describe_dataset', 'Inspect a dataset schema, units and source availability.',
             {'dataset': _DATASET}, ['dataset']),
            ('get_records', 'Look up a batch of nuclides and report failures per nuclide.',
             {'dataset': _DATASET, 'fields': _FIELDS, 'limit': _LIMIT,
              'all_fits': {'type': 'boolean'},
              'nuclides': {'type': 'array', 'minItems': 1, 'maxItems': 50,
                           'items': _NUCLIDE}}, ['dataset', 'nuclides']),
            ('query_records', 'Query a page of RIPL records with provenance.',
             {'dataset': _DATASET, **_QUERY}, ['dataset']),
            ('compare_records', 'Retrieve independently cited records using nuclide or Z and A.',
             {'dataset': _DATASET, 'other_dataset': _DATASET, 'Z': _Z, 'A': _A, 'nuclide': _NUCLIDE,
              'fields': _FIELDS, 'other_fields': _FIELDS, 'limit': _LIMIT,
              'other_library': {'type': 'string', 'description': 'A configured library name.'}},
             ['dataset', 'other_dataset']),
        )
        definitions = deepcopy([
            {'name': name, 'description': description, 'parameters': {
                'type': 'object', 'properties': properties, 'required': required,
                'additionalProperties': False,
            }}
            for name, description, properties, required in tools
        ])
        if provider == 'portable':
            return definitions
        if provider == 'openai':
            return [{'type': 'function', **definition, 'strict': False}
                    for definition in definitions]
        if provider == 'anthropic':
            return [{'name': item['name'], 'description': item['description'],
                     'input_schema': item['parameters']} for item in definitions]
        raise QueryError('invalid_arguments', 'Use portable, openai, or anthropic tool schemas.')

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
