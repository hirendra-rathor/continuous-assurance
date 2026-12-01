"""Dispatch disjoint alternatives and check JSON uniqueness without pairwise scans."""

import math

from jsonschema import Draft202012Validator, validators
from jsonschema.exceptions import ValidationError


def _json_key(value):
    """Hash JSON equality, retaining the distinction between booleans and numbers."""
    if isinstance(value, dict):
        return ('object', frozenset((key, _json_key(item)) for key, item in value.items()))
    if isinstance(value, list):
        return ('array', tuple(_json_key(item) for item in value))
    if isinstance(value, bool):
        return ('boolean', value)
    # String hashes avoid the predictable collisions of integer hashing.
    # Exact ratios retain equality between integers and integral floats.
    if isinstance(value, int):
        return ('number', hex(value), '0x1')
    if isinstance(value, float) and math.isfinite(value):
        numerator, denominator = value.as_integer_ratio()
        return ('number', hex(numerator), hex(denominator))
    return ('scalar', value)


def _unique_items(validator, unique, instance, schema):
    if not unique or not validator.is_type(instance, 'array'):
        return
    seen = set()
    for item in instance:
        key = _json_key(item)
        if key in seen:
            yield ValidationError(f'{instance!r} has non-unique elements')
            return
        seen.add(key)


def _discriminator(branches):
    """Require an object and a distinct string constant in every alternative."""
    choices = None
    for index, branch in enumerate(branches):
        if not isinstance(branch, dict) or branch.get("type") != "object" or "$schema" in branch:
            return None
        fields = {
            name: rule["const"]
            for name, rule in branch.get("properties", {}).items()
            if name in branch.get("required", ()) and isinstance(rule, dict)
            and isinstance(rule.get("const"), str)
        }
        if choices is None:
            choices = {name: {value: index} for name, value in fields.items()}
        else:
            for name in tuple(choices):
                value = fields.get(name)
                if value is None or value in choices[name]:
                    del choices[name]
                else:
                    choices[name][value] = index
    return next(iter(choices.items()), None) if choices else None


def dispatch_validator():
    """Give one prepared resource set its own bounded-lifetime dispatch plans."""
    plans = {}
    ordinary_one_of = Draft202012Validator.VALIDATORS["oneOf"]

    def one_of(validator, branches, instance, schema):
        key = id(branches)
        if key not in plans:
            # Retain branches with the plan so Python cannot recycle their id.
            plans[key] = (branches, _discriminator(branches))
        plan = plans[key][1]
        if plan is not None and validator.is_type(instance, "object"):
            name, choices = plan
            value = instance.get(name)
            if isinstance(value, str) and value in choices:
                index = choices[value]
                errors = validator.descend(instance, branches[index], schema_path=index)
                if next(errors, None) is None:
                    return
        # Invalid or ambiguous input follows the original path, including the
        # contexts, schema paths, and independent faults used by _field_errors.
        yield from ordinary_one_of(validator, branches, instance, schema)

    return validators.extend(Draft202012Validator, {"oneOf": one_of, "uniqueItems": _unique_items})
