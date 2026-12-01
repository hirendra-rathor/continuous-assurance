"""Repository commands use the same schema identifiers and resolver as the runtime."""

from continuous_assurance.contract_validation.schema_uris import (
    CONTRACTS_ROOT,
    CORE_SCHEMA_PACKAGE,
    DOMAIN_TAXONOMY_ROOT,
    SCHEMA_ID_PREFIX,
    SCHEMA_SEGMENT_PATTERN,
    SCHEMA_SUFFIX,
    TAXONOMY_ROOT,
    local_schema_resolver,
    schema_id,
    schema_id_for_path,
    schema_id_for_repo_path,
    schema_path_for_id,
)
