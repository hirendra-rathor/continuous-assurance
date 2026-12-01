"""Assemble snapshot exchanges from one prepared graph and qualified scopes.

The caller supplies availability and owns qualification before retention. This
shared projection does not validate a model or decide whether it can be served.
"""

from base64 import b64encode
from uuid import uuid4

from continuous_assurance.contract_validation.schema_uris import schema_id
from ..repository_files import AREA_REPOSITORY
from ..repository_sources.models import LoadedAreaSources
from ..semantic_areas import SemanticAreaCatalog
from .models import GRAPH_RECORDS


def snapshot_payload(preparation, build_id, availability):
    prepared, compiled = preparation.prepared, preparation.compiled
    loaded, projection = prepared.loaded, compiled.graph_facts
    definitions = SemanticAreaCatalog.from_prepared(
        LoadedAreaSources(loaded.areas, tuple(f for f in loaded.files if f.source.repository == AREA_REPOSITORY), ()),
        prepared.definitions,
    ).to_dict()
    return {
        "schema": schema_id("corpus-snapshot"),
        "id": str(uuid4()), "build_id": build_id,
        "inputs": loaded.inputs,
        "graph": {key: projection[key] for key in GRAPH_RECORDS},
        "documents": prepared.source_facts["documents"],
        # Structural validation removes colliding identities before decoding;
        # the decoder also rejects repeated Aspect kinds within each Facet.
        # Each retained reading declaration therefore has a unique identity.
        "content_locations": {
            declaration.value["id"]: declaration.content_location
            for declaration in prepared.declarations.declarations
            if declaration.content_location is not None
        },
        "definitions": definitions,
        "availability": availability,
        "content": [
            {"source": item.source.binding(), "roles": sorted(item.roles), "encoding": "base64",
             "bytes": b64encode(item.content).decode("ascii")} for item in loaded.files
        ],
    }
