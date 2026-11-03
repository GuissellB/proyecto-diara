"""Esquema de transporte compacto; el contrato completo se valida localmente."""

def transport_schema(schema):
    result = {}
    kind = schema.get('type')
    if isinstance(kind, list):
        kind = [item for item in kind if item != 'null']
        if 'null' in schema['type']:
            result['nullable'] = True
        kind = kind[0] if len(kind) == 1 else kind
    if not kind and ('enum' in schema or 'const' in schema):
        kind = 'string'
    if kind:
        result['type'] = kind.upper()
    for field in ('required', 'enum', 'minimum', 'maximum'):
        if field in schema:
            result[field] = schema[field]
    if 'const' in schema:
        result['enum'] = [schema['const']]
    if 'properties' in schema:
        result['properties'] = {name: transport_schema(value)
                                for name, value in schema['properties'].items()}
    if 'items' in schema:
        result['items'] = transport_schema(schema['items'])
    # Bounds across nested lists can make the decoder schema excessively complex.
    # Keep the evidence count in transport; all other limits remain local.
    if schema.get('type') == 'array' and schema.get('maxItems') == 5:
        result['maxItems'] = '5'
        result['description'] = 'De una a cinco evidencias distintas, cada frase de máximo 100 caracteres.'
    if schema.get('type') == 'string' and schema.get('maxLength'):
        result['description'] = f"Texto breve, máximo {schema['maxLength']} caracteres."
    return result
