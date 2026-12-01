"""Index captured definitions independently of corpus instance participation."""

from collections import defaultdict

from .models import GraphAccessError


class RegistryIndex:
    def __init__(self, records, areas):
        self.areas = {area["id"] for area in areas}
        self.records = tuple(sorted(records, key=lambda record: (record["category"], record["id"])))
        self.by_key = defaultdict(list)
        self.categories = defaultdict(set)
        for record in self.records:
            self.by_key[record["category"], record["id"]].append(record)
            self.categories[record["id"]].add(record["category"])

    def validate_selection(self, selection):
        area = selection.get("area")
        if area is not None and area not in self.areas:
            raise GraphAccessError("invalid-selection", f"Unknown captured Semantic Area: {area}. Discover an area from the snapshot description.", argument="/selection/area")

    def focused(self, category, identity, area):
        records = self.by_key.get((category, identity), ())
        if not records:
            if identity in self.categories:
                expected = ", ".join(sorted(self.categories[identity]))
                raise GraphAccessError("invalid-selection", f"Definition {identity} belongs to category {expected}; correct registry_category.", argument="/registry_category")
            raise GraphAccessError("identity-not-found", f"No captured definition {identity}. Discover registry IDs in the requested category.", argument="/registry_id")
        if len(records) != 1:
            raise GraphAccessError("scope-unavailable", f"Definition {identity} has ambiguous registrations; inspect snapshot diagnostics.", argument="/registry_id")
        record = records[0]
        if area is not None and record.get("area") != area:
            raise GraphAccessError("invalid-selection", f"Definition {identity} is not owned by {area}; correct or omit selection.area.", argument="/selection/area")
        return record

    def query(self, query, selection, work):
        area = selection.get("area")
        if query.registry_id is not None:
            record = self.focused(query.registry_category, query.registry_id, area)
            work.spend()
            return [{"category": "registry", "definition": record}]
        records = []
        for definition in self.records:
            if not work.spend():
                break
            if ((query.registry_category is None or definition["category"] == query.registry_category)
                    and (area is None or definition.get("area") == area)):
                records.append({"category": "registry", "definition": definition})
        return records
