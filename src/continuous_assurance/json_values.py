"""Bound the expanded structure of JSON-shaped values before recursive consumers."""


MAX_JSON_NODES = 1_000_000
MAX_JSON_CHARACTERS = 128 * 1024 * 1024


class JsonCapacityError(ValueError):
    """A JSON-shaped value exceeds the supported expanded size."""


def check_json_structure(value):
    # Count expanded work before serialization. Memoized subtree costs allow
    # ordinary shared values but reject alias bombs without expanding them.
    costs = {}
    active = set()

    def cost(item, depth):
        if depth > 128:
            raise RecursionError("JSON nesting exceeds the validator's capacity")
        if isinstance(item, (dict, list)):
            identity = id(item)
            if identity in active:
                raise ValueError("Circular reference detected")
            if identity in costs:
                nodes, characters, height = costs[identity]
                if depth + height > 128:
                    raise RecursionError("JSON nesting exceeds the validator's capacity")
                return nodes, characters, height
            active.add(identity)
            nodes, characters, height = 1, 2, 0
            if isinstance(item, dict):
                if any(not isinstance(key, str) for key in item):
                    raise ValueError("JSON object keys must be strings")
                characters += sum(6 * len(key) + 4 for key in item)
                children = item.values()
            else:
                children = item
            for child in children:
                child_nodes, child_characters, child_height = cost(child, depth + 1)
                height = max(height, child_height + 1)
                nodes += child_nodes
                characters += child_characters + 2
                if nodes > MAX_JSON_NODES or characters > MAX_JSON_CHARACTERS:
                    raise JsonCapacityError("JSON expanded value exceeds the validation limit")
            active.remove(identity)
            costs[identity] = (nodes, characters, height)
            return nodes, characters, height
        if not isinstance(item, (str, bool, int, float, type(None))):
            raise ValueError(f"not a JSON value: {type(item).__name__}")
        if isinstance(item, str):
            characters = 6 * len(item) + 2
        elif isinstance(item, int) and not isinstance(item, bool):
            # An upper bound on decimal digits avoids converting huge integers.
            characters = item.bit_length() * 30103 // 100000 + 2
        else:
            characters = 32
        return 1, characters, 0

    nodes, characters, _ = cost(value, 0)
    if nodes > MAX_JSON_NODES or characters > MAX_JSON_CHARACTERS:
        raise JsonCapacityError("JSON expanded value exceeds the validation limit")
