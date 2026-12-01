"""Decode self-described YAML members without relaxing their lexical rules."""

from urllib.parse import urldefrag

import yaml

from continuous_assurance.contract_validation.schema_uris import schema_id
from continuous_assurance.yaml_loader import YamlLoadError, decode_context_yaml, load_yaml_bytes


CONTEXT_SCHEMA = schema_id("corpus-context")


def read_metadata(content: bytes):
    """Apply the corpus context's existing alias/tag restriction when declared."""
    payload = load_yaml_bytes(content)
    if isinstance(payload, dict) and isinstance(payload.get('schema'), str):
        uri, _ = urldefrag(payload['schema'])
        if uri == CONTEXT_SCHEMA:
            try:
                payload, _ = decode_context_yaml(content.decode('utf-8'))
            except yaml.YAMLError as exc:
                raise YamlLoadError(str(exc)) from exc
    return payload
