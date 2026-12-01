"""Facet summaries retain underlying records and distinguish authored Facet claims."""

from collections import defaultdict
from .index import endpoints, predicate


def summarize(index, records):
    groups, result = defaultdict(list), []
    for record in records:
        source, target = endpoints(record)
        first, last = index.facet(source), index.facet(target)
        if (record["category"] == "structural" or not first or not last
                or (first, last) == (source, target)):
            result.append(record)
        else:
            groups[first, last, record["category"], predicate(record)].append(record)
    for (source, target, category, kind), supports in groups.items():
        result.append({"category": "derived", "derivation": "facet-connections",
                       "source": source, "target": target, "connection_category": category,
                       "predicate": kind, "count": len(supports),
                       "supports": sorted(supports, key=index.connection_key)})
    return result
