"""Exercise Design Explorer query validation before catalog or reader dispatch.

Unit cases cover wire encoding and bounds. Runtime cases use real response
schemas and prohibit reader construction; corpus semantics have separate tests.
"""

from urllib.parse import urlencode

import pytest

from continuous_assurance_design_explorer.runtime import DesignExplorerRuntime
from continuous_assurance_design_explorer.http_queries import InvalidQuery, query_parameters
from design_explorer_test_support import REPO_ROOT


@pytest.mark.parametrize("query, message", [
    ("x=" + "a" * 16_384, "The query exceeds 16384 characters."),
    ("x=%ZZ", "The query contains an invalid percent escape."),
    ("x=%ff", "The query must contain at most 32 well-formed UTF-8 parameters."),
    ("&".join(f"x{i}=a" for i in range(33)), "The query must contain at most 32 well-formed UTF-8 parameters."),
    ("x", "The query must contain at most 32 well-formed UTF-8 parameters."),
    ("x=a&x=b", "Select one non-empty value for each query parameter."),
    ("x=", "Select one non-empty value for each query parameter."),
    ("=x", "Select one non-empty value for each query parameter."),
    ("x=" + "a" * 8193, "Query names and values must not exceed 8192 characters."),
    ("a" * 8193 + "=x", "Query names and values must not exceed 8192 characters."),
    ("x=%0d%0a", "Query names and values must not contain control characters."),
    ("x%7f=a", "Query names and values must not contain control characters."),
])
def test_malformed_queries_have_bounded_diagnostics(query, message):
    with pytest.raises(InvalidQuery) as error:
        query_parameters(query)
    assert str(error.value) == message


def test_query_boundaries_and_encoded_unicode_are_accepted():
    assert query_parameters("title=R%C3%A9sum%C3%A9%20%26%20evidence") == {"title": "Résumé & evidence"}
    assert query_parameters("x=" + "a" * 8192) == {"x": "a" * 8192}
    assert len(query_parameters("&".join(f"x{i}=a" for i in range(32)))) == 32
    query = "a=" + "x" * 8189 + "&b=" + "y" * 8190
    assert len(query) == 16_384
    assert set(query_parameters(query)) == {"a", "b"}


@pytest.fixture
def runtime(tmp_path, monkeypatch):
    runtime = DesignExplorerRuntime(REPO_ROOT, source_root=tmp_path)

    def forbidden(*args, **kwargs):
        raise AssertionError("Invalid queries must not construct readers")

    monkeypatch.setattr(runtime.snapshots, "reader", forbidden)
    return runtime


@pytest.mark.parametrize("route, query", [
    ("system", "repository_id=%ZZ&branch=main"),
    ("perspective", "snapshot_id=s1&perspective_id=%0d%0a"),
    ("facet-connection", "snapshot_id=s1&focus_id=%ff"),
])
def test_each_route_family_rejects_malformed_wire_values(runtime, route, query):
    result = runtime.continuous_assurance_get("/api/design-explorer/continuous-assurance/" + route, query)
    assert result.status == 400
    assert result.payload["error"]["code"] == "invalid-request"


@pytest.mark.parametrize("field, value", [
    ("limit", "0"), ("limit", "01"), ("limit", "-1"),
    ("limit", "１"), ("limit", "201"), ("limit", "1" * 4301),
    ("support_limit", "2001"),
])
def test_connection_bounds_fail_before_integer_conversion_or_reader_access(runtime, field, value):
    query = urlencode({"snapshot_id": "s1", "focus_id": "demo:choice", field: value})
    result = runtime.continuous_assurance_get("/api/design-explorer/continuous-assurance/facet-connection", query)
    assert result.status == 400
    assert result.payload["error"] == {
        "code": "invalid-request", "message": f"Invalid {field} bound.",
        "system_api_href": "/api/design-explorer/continuous-assurance/system",
    }


@pytest.mark.parametrize("limit, support_limit", [("1", "1"), ("200", "2000")])
def test_valid_bounds_reach_snapshot_lookup(runtime, monkeypatch, limit, support_limit):
    looked_up = []
    monkeypatch.setattr(runtime.snapshots, "reader", lambda snapshot: looked_up.append(snapshot))
    query = urlencode({"snapshot_id": "s1", "focus_id": "demo:choice", "limit": limit, "support_limit": support_limit})
    result = runtime.continuous_assurance_get("/api/design-explorer/continuous-assurance/facet-connection", query)
    assert looked_up == ["s1"]
    assert result.status == 503
    assert result.payload["error"]["code"] == "snapshot-unavailable"


def test_request_bounds_and_enumerations_come_from_the_packaged_contract(tmp_path, monkeypatch):
    import yaml
    from continuous_assurance_design_explorer.features.continuous_assurance import api

    contract = yaml.safe_load(api.DEFAULT_OPENAPI_CONTRACT.read_text())
    route = "/api/design-explorer/continuous-assurance/system-map"
    parameters = contract["paths"][route]["get"]["parameters"]
    next(p for p in parameters if p.get("name") == "limit")["schema"]["maximum"] = 2
    next(p for p in parameters if p.get("name") == "direction")["schema"]["enum"] = ["incoming"]
    path = tmp_path / "contract.yaml"
    path.write_text(yaml.safe_dump(contract))
    monkeypatch.setattr(api, "DEFAULT_OPENAPI_CONTRACT", path)
    runtime = DesignExplorerRuntime(REPO_ROOT, source_root=tmp_path)
    base = {"snapshot_id": "s1", "operation": "neighbors", "focus_id": "demo:choice"}
    for params, status in [({"limit": "2", "direction": "incoming"}, 503),
                           ({"limit": "3"}, 400), ({"direction": "both"}, 400)]:
        result = runtime.continuous_assurance_get(route, urlencode(base | params))
        assert result.status == status, result.payload
