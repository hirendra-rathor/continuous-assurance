"""Restrict OPA to deterministic builtins for every production policy caller."""

from functools import lru_cache
import json

from .policy_executable import PolicyEvaluatorError
from .policy_process import PolicyResourceError, run_policy


# Explicitly reviewed pure operations. Schema resolution and template execution
# are excluded; a newly shipped builtin never inherits a family permission.
REVIEWED_BUILTINS = frozenset({
    'abs',
    'all',
    'and',
    'any',
    'array.concat',
    'array.flatten',
    'array.reverse',
    'array.slice',
    'assign',
    'bits.and',
    'bits.lsh',
    'bits.negate',
    'bits.or',
    'bits.rsh',
    'bits.xor',
    'ceil',
    'concat',
    'contains',
    'count',
    'div',
    'endswith',
    'eq',
    'equal',
    'floor',
    'format_int',
    'graph.reachable',
    'graph.reachable_paths',
    'gt',
    'gte',
    'indexof',
    'internal.member_2',
    'internal.member_3',
    'intersection',
    'is_array',
    'is_boolean',
    'is_null',
    'is_number',
    'is_object',
    'is_set',
    'is_string',
    'json.filter',
    'json.is_valid',
    'json.marshal',
    'json.marshal_with_options',
    'json.patch',
    'json.remove',
    'json.unmarshal',
    'lower',
    'lt',
    'lte',
    'max',
    'min',
    'minus',
    'mul',
    'neq',
    'numbers.range',
    'numbers.range_step',
    'object.filter',
    'object.get',
    'object.keys',
    'object.remove',
    'object.subset',
    'object.union',
    'object.union_n',
    'or',
    'plus',
    'product',
    'regex.find_all_string_submatch_n',
    'regex.find_n',
    'regex.globs_match',
    'regex.is_valid',
    'regex.match',
    'regex.replace',
    'regex.split',
    'regex.template_match',
    'rem',
    'replace',
    'round',
    'semver.compare',
    'semver.is_valid',
    'sort',
    'split',
    'sprintf',
    'startswith',
    'strings.any_prefix_match',
    'strings.any_suffix_match',
    'strings.count',
    'strings.replace_n',
    'strings.reverse',
    'strings.split_n',
    'substring',
    'sum',
    'to_number',
    'trim',
    'trim_left',
    'trim_prefix',
    'trim_right',
    'trim_space',
    'trim_suffix',
    'type_name',
    'union',
    'upper',
    'walk',
    'yaml.is_valid',
    'yaml.marshal',
    'yaml.unmarshal',
})


@lru_cache(maxsize=4)
def deterministic_capabilities(opa: str) -> dict:
    """Use deterministic builtins only; each newly permitted builtin requires review."""
    try:
        completed = run_policy(
            [opa, "capabilities", "--current"],
        )
        if completed.returncode:
            raise PolicyEvaluatorError(
                "OPA could not describe its available capabilities."
            )
        capabilities = json.loads(completed.stdout)
        if (
            not isinstance(capabilities, dict)
            or not isinstance(capabilities.get("builtins"), list)
            or any(
                not isinstance(item, dict) or not isinstance(item.get("name"), str)
                for item in capabilities["builtins"]
            )
        ):
            raise ValueError("OPA returned an invalid capabilities document.")
    except PolicyResourceError as exc:
        raise PolicyEvaluatorError("OPA could not describe its capabilities within the execution budget.") from exc
    except (OSError, ValueError) as exc:
        raise PolicyEvaluatorError(f"Cannot obtain OPA capabilities: {exc}") from exc
    capabilities["builtins"] = [
        item
        for item in capabilities["builtins"]
        if item["name"] in REVIEWED_BUILTINS
    ]
    capabilities["allow_net"] = []
    return capabilities
