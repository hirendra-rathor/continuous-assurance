"""Pagination and cache units use synthetic, already evaluated result records.

These tests cover support budgets, outer record positions, continuation ranges,
and bounded retention.
Public request validation and real policy availability belong to integration.
"""

from itertools import accumulate

import pytest

from continuous_assurance.graph_access import GraphAccessError
from continuous_assurance.graph_access.cache import QueryCache, QueryEvaluation
from continuous_assurance.graph_access.pagination import record_page, record_position


def group(name, size):
    return {"category": "derived", "source": name, "target": "target",
            "count": size, "supports": [{"id": f"{name}-{i}"} for i in range(size)]}


def evaluation(records, *, summaries=False):
    offsets = tuple(accumulate((len(r["supports"]) if r["category"] == "derived" else 1
                                for r in records), initial=0)) if summaries else ()
    return QueryEvaluation(tuple(records), (), (), (), (), False, offsets)


def test_a_large_summary_continues_without_losing_supports():
    result = evaluation([group("first", 7)], summaries=True)
    offset, supports, positions = 0, [], []
    while offset is not None:
        page, offset = record_page(result, offset, limit=1, support_limit=2)
        assert len(page) == 1
        record = page[0]
        assert record["count"] == len(record["supports"]) <= 2
        assert record["total_supports"] == 7
        supports.extend(record["supports"])
        positions.append(record["support_offset"])
    assert supports == result.records[0]["supports"]
    assert positions == [0, 2, 4, 6]


def test_the_support_budget_is_shared_across_groups_and_keeps_authored_records():
    authored = {"category": "relationship-claim", "claim": {"id": "authored"}}
    result = evaluation([group("first", 3), group("second", 4), authored], summaries=True)
    first, cursor = record_page(result, 0, limit=3, support_limit=5)
    assert [r["count"] for r in first] == [3, 2] and cursor == 5
    assert record_position(result, 0) == 0
    assert record_position(result, cursor) == 1
    last, cursor = record_page(result, cursor, limit=3, support_limit=2)
    assert last[0]["support_offset"] == 2 and last[0]["count"] == 2
    assert last[1] == authored and cursor is None
    assert [*first[1]["supports"], *last[0]["supports"]] == result.records[1]["supports"]
    assert record_position(result, 7) == 2


@pytest.mark.parametrize("summaries", [False, True])
def test_page_ranges_reject_outside_continuations_and_allow_empty_results(summaries):
    assert record_page(evaluation([], summaries=summaries), 0, 1, 1) == ((), None)
    result = evaluation([group("first", 3)] if summaries else [{"category": "node"}], summaries=summaries)
    with pytest.raises(GraphAccessError) as error:
        record_page(result, 3 if summaries else 1, 1, 1)
    assert error.value.code == "invalid-cursor"


def test_query_cache_evicts_by_recency_and_rejects_oversized_results():
    cache = QueryCache(max_entries=2, max_weight=5)
    first = evaluation([{"category": "node"}])
    second = evaluation([{"category": "node"}, {"category": "node"}])
    cache.put("first", first)
    cache.put("second", second)
    assert cache.get("first") is first
    cache.put("third", second)
    assert cache.get("second") is None and cache.get("first") is first
    cache.put("large", evaluation([group("group", 20)], summaries=True))
    assert cache.get("large") is None and cache.get("third") is second
    # Replacing an entry must release its earlier weight.
    cache.put("third", first)
    cache.put("fourth", second)
    assert cache.get("first") is None and cache.get("third") is first
    assert cache.get("fourth") is second


def test_query_cache_counts_nested_supports_and_empty_entries():
    cache = QueryCache(max_entries=3, max_weight=5)
    small = evaluation([group("group", 2)])
    cache.put("one", small)
    cache.put("two", small)
    assert cache.get("one") is None and cache.get("two") is small
    for i in range(5):
        cache.put(str(i), evaluation([]))
    assert cache.get("0") is None and cache.get("4") is not None
