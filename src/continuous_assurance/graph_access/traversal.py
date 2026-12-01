"""Bounded graph operations preserve stored direction during incoming traversal."""

from collections import deque
from .index import endpoints, predicate


class QueryWork:
    def __init__(self, limit, index):
        self.limit, self.index, self.used = limit, index, 0
        self.reasons, self.unavailable, self.scopes = set(), set(), set()
        self.diagnostics = {}

    def spend(self):
        if self.used >= self.limit:
            self.reasons.add("max-work")
            return False
        self.used += 1
        return True

    def admit(self, identity):
        owners = self.index.owners.get(identity, set())
        self.scopes.update(owners & self.index.available)
        if identity not in self.index.visible or identity in self.index.ambiguous:
            self.unavailable.update(owners - self.index.available)
            if identity in self.index.ambiguous or not owners or any(p not in self.index.availability for p in owners):
                self.diagnostics[identity] = self.index.unavailable_diagnostics(identity)
            return False
        return True


def accepts(record, query, *, dependencies=False):
    if dependencies and not (record["category"] == "structural" and predicate(record) == "depends-on"):
        return False
    return record["category"] in query.categories and (
        not query.predicates or predicate(record) in query.predicates
    )


def endpoint_perspectives_match(index, record, query, work):
    """Exclude known mismatches before reporting potentially relevant unknowns."""
    unresolved = []
    for identity, selected in zip(endpoints(record), (query.source_perspective, query.target_perspective), strict=True):
        if selected is None:
            continue
        owners = index.owners.get(identity)
        if identity in index.ambiguous or not owners:
            unresolved.append(identity)
        elif selected not in owners:
            return False
    for identity in unresolved:
        work.admit(identity)
    return not unresolved


def connections(index, focus, query, work):
    seen, result = set(), []
    work.scopes.update(p for p in (query.source_perspective, query.target_perspective) if p is not None)
    for identity in index.descendants(focus):
        if not work.spend():
            break
        work.admit(identity)
        for record, _target, _direction in index.neighbors(identity, query.direction):
            if not work.spend():
                return result
            key = index.connection_key(record)
            if key in seen or not accepts(record, query):
                continue
            seen.add(key)
            if not endpoint_perspectives_match(index, record, query, work):
                continue
            admitted = [work.admit(node) for node in endpoints(record)]
            if all(admitted):
                result.append(record)
    return result


def walk(index, focus, query, work, *, dependencies=False):
    pending = deque([([focus], [], [])])
    seen, edges, result = {focus}, set(), []
    while pending:
        nodes, records, directions = pending.popleft()
        for record, target, direction in index.neighbors(nodes[-1], query.direction):
            if not work.spend():
                return result
            if not accepts(record, query, dependencies=dependencies) or (not dependencies and target in nodes):
                continue
            key = index.connection_key(record) if dependencies else None
            if dependencies and key in edges:
                continue
            if not work.admit(target):
                continue
            if len(records) >= query.max_depth:
                work.reasons.add("max-depth")
                continue
            step = (nodes + [target], records + [record], directions + [direction])
            if dependencies:
                edges.add(key)
                result.append(record)
                if target not in seen:
                    seen.add(target)
                    pending.append(step)
            elif target == query.target:
                result.append({"category": "path", "nodes": step[0],
                               "connections": step[1], "directions": step[2]})
            else:
                pending.append(step)
    return result
