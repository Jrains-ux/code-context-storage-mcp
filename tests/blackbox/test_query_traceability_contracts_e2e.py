"""Response/error contract checks for module 06."""

import pytest


def _ctx(client):
    return client.call("search_nodes", {"repository_id": "order-service",
        "target_commit": "1111111111111111111111111111111111111111",
        "terms": ["timeout"], "limit": 10})["execution_context"]


def test_execution_context_contains_snapshot_and_trace(client):
    context = _ctx(client)
    assert {"repository_id", "source_revision", "snapshot_id", "query_trace_id", "degraded", "degradation_reasons"} <= set(context)
    assert context["snapshot_id"]
    assert context["query_trace_id"]
    assert context["degraded"] is False
    assert context["degradation_reasons"] == []


def test_explicit_snapshot_is_required_for_historical_reads(client):
    context = _ctx(client)
    response = client.call("get_nodes", {"repository_id": "order-service",
        "target_commit": context["source_revision"], "snapshot_id": context["snapshot_id"],
        "node_ids": ["query-node"]})
    client.assert_same_snapshot(response, context["snapshot_id"])
    missing = client.call("get_nodes", {"repository_id": "order-service",
        "target_commit": context["source_revision"], "snapshot_id": "not-published",
        "node_ids": ["query-node"]})
    assert client.normalize_error(missing).get("code") in {"SNAPSHOT_NOT_PUBLISHED", "SNAPSHOT_NOT_FOUND", "NOT_FOUND"}


@pytest.mark.parametrize("tool,payload", [
    ("search_nodes", {"terms": []}),
    ("semantic_term_search", {"terms": []}),
    ("traverse_graph", {"start_node_ids": [], "depth": 1}),
    ("find_paths", {"start_node_ids": [], "target_node_ids": []}),
    ("analyze_impact", {"start_node_ids": [], "direction": "sideways"}),
])
def test_invalid_query_inputs_are_errors_or_structured_empty(client, tool, payload):
    response = client.call(tool, {"repository_id": "order-service",
        "target_commit": "1111111111111111111111111111111111111111", **payload})
    assert isinstance(response, dict)
    assert "error" in response or any(key in response for key in ("nodes", "matches", "paths", "edges"))


def test_truncation_and_degradation_are_not_inferred_from_empty_results(client):
    response = client.call("traverse_graph", {"repository_id": "order-service",
        "target_commit": "1111111111111111111111111111111111111111",
        "start_node_ids": ["query-node"], "depth": 0, "node_budget": 1, "edge_budget": 1})
    assert isinstance(response, dict)
    if "truncated" in response:
        assert isinstance(response["truncated"], bool)
    context = response.get("execution_context", {})
    if context:
        assert isinstance(context.get("degraded", False), bool)
        assert isinstance(context.get("degradation_reasons", []), list)
