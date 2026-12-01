"""Qualify Design Explorer reading responses for reconciled relationships with real policies.

The shared six-area fictional corpus supplies the compiler inputs. These HTTP
adapter checks own endpoint links, owning articles, and support/evidence pages;
Graph Access and lens semantics are qualified in the shared integration suite.
"""

from urllib.parse import parse_qs, urlsplit

import pytest

from continuous_assurance.contract_validation.schemas import validate_payload
from tests.integration.lenses.compact_support import (
    navigation_inputs, compact_inputs, NAVIGATION_PAIRS, endpoint, owning_facet,
    REALIZATION_PREDICATES, VERIFICATION_PREDICATES,
)
from test_connected_views import connected_runtime, ready, request
from test_corpus_reading import get_link
from test_snapshot_store import compilation_inputs, workspace_inputs, repository




@pytest.fixture
def validation_inputs(navigation_inputs):
    return navigation_inputs


def test_incoming_claims_and_summaries_link_to_canonical_articles(connected_runtime, repository):
    runtime = connected_runtime
    status = ready(runtime)
    snapshot = status["snapshot_id"]
    nodes = {node["id"]: node for node in runtime.snapshots.snapshot(snapshot).graph["nodes"]}
    for predicate in ("subsystem-design:uses-state", "verification:targets-for-testing",
                      "subsystem-interfaces:binds-provider"):
        source, target = map(endpoint, NAVIGATION_PAIRS[predicate])
        for aggregate in ("false", "true"):
            response = request(runtime, snapshot, "facet-connection", focus_id=target,
                               category="claims", direction="incoming", aggregate=aggregate)
            assert response.status == 200, response.payload
            page = response.payload
            assert validate_payload(repository, "design-explorer-reading", page) == []
            records = page["connection_result"]["records"]
            if aggregate == "true":
                group = next(r for r in records if r.get("predicate") == predicate)
                assert group["category"] == "derived"
                assert (group["source"], group["target"]) == (owning_facet(nodes[source]), owning_facet(nodes[target]))
                records = group["supports"]
            claim = next(r["claim"] for r in records if r["claim"]["predicate"] == predicate)
            assert (claim["source"], claim["target"]) == (source, target)
            assert claim["context"] and claim["evidence"]
            references = {item["id"]: item for item in page["endpoints"]}
            for identity in (source, target):
                href = references[identity]["href"]
                article = get_link(runtime, href)
                assert article.status == 200 and article.payload["id"] == owning_facet(nodes[identity])
                fragment = urlsplit(href).fragment
                if identity != owning_facet(nodes[identity]):
                    assert fragment and f'id="{fragment}"' in article.payload["article"]["html"]
                else:
                    assert not fragment
            assert {item["id"] for item in page["evidence"]} >= set(claim["evidence"])


def test_reviewed_question_actions(connected_runtime):
    runtime = connected_runtime
    snapshot = ready(runtime)["snapshot_id"]
    for lens, predicates in (("how-is-this-realized", REALIZATION_PREDICATES),
                              ("what-verifies-this", VERIFICATION_PREDICATES)):
        for predicate in predicates:
            target = endpoint(NAVIGATION_PAIRS[predicate][1])
            response = request(runtime, snapshot, "facet-connection", focus_id=target)
            assert response.status == 200, response.payload
            action = next(item for item in response.payload["lenses"] if item["id"] == lens)
            assert action["state"] == "matched" and action["complete"]
            href = urlsplit(action["href"])
            assert href.path == "/continuous-assurance/connected-model/"
            assert parse_qs(href.query) == {
                "snapshot_id": [snapshot], "focus_id": [target], "lens_id": [lens],
            }
            response = get_link(runtime, action["href"])
            assert response.status == 200, response.payload
            result = response.payload["lens_result"]
            assert result["state"] == "matched" and result["complete"]
            assert predicate in {r["claim"]["predicate"] for r in result["records"]}
            if lens == "what-verifies-this":
                assert result["lens"]["title"] == "What tests target this?"


@pytest.mark.parametrize("predicate", [
    "subsystem-interfaces:binds-provider", "subsystem-interfaces:uses-interface",
])
def test_evidence_continuations_preserve_derived_and_authored_claims(connected_runtime, predicate):
    runtime = connected_runtime
    snapshot = ready(runtime)["snapshot_id"]
    target = endpoint(NAVIGATION_PAIRS[predicate][1])
    options = dict(focus_id=target, direction="incoming", category="claims",
                   aggregate="true", support_limit=1)
    pages, supports = [], []
    while True:
        response = request(runtime, snapshot, "facet-connection", **options)
        assert response.status == 200, response.payload
        page = response.payload
        pages.append(page)
        for group in page["connection_result"]["records"]:
            for record in group.get("supports", [group]):
                claim = record["claim"]
                assert {item["id"] for item in page["evidence"]} >= set(claim["evidence"])
                if claim["predicate"] == predicate:
                    supports.append(claim)
        cursor = page["connection_result"]["next_cursor"]
        if cursor is None:
            break
        options["cursor"] = cursor
    assert pages[-1]["complete"]
    if predicate == "subsystem-interfaces:binds-provider":
        assert len(pages) > 1
        assert len(supports) == len({c["id"] for c in supports}) == 2
        assert len({tuple(c["evidence"]) for c in supports}) == 2
    else:
        claim, = supports
        assert claim["predicate"] == predicate
        assert {r["category"] for p in pages for r in p["connection_result"]["records"]} == {"derived"}
