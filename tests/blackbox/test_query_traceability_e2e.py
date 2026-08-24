"""Module 06 query/traceability checks at the public MCP boundary."""

import json
from pathlib import Path

import pytest

from tests.blackbox.query_traceability_harness import QueryTraceHarness


ROOT = Path(__file__).parents[1] / "fixtures" / "query_traceability"
REPO = "order-service"
COMMIT = "1111111111111111111111111111111111111111"


def _context(snapshot=None):
    value = {"repository_id": REPO, "target_commit": COMMIT}
    if snapshot:
        value["snapshot_id"] = snapshot
    return value


def test_query_fixtures_are_defined():
    records = [json.loads((ROOT / name / "manifest.json").read_text(encoding="utf-8"))
               for name in ("unique_accepted", "ambiguous_context", "no_trusted_mapping")]
    assert len(records) == 3
    assert all(record["repository_id"] == REPO for record in records)
    assert all(record["source_revision"] for record in records)


def test_public_query_surface_and_trace_boundary(client):
    expected = {"search_nodes", "get_nodes", "get_edges", "traverse_graph", "find_paths",
                "analyze_impact", "evidence_get", "code_context_get", "semantic_term_search"}
    assert expected <= client.discover_tools()
    result = client.call("evidence_verify", {**_context("missing"), "evidence_ids": ["ev-x"]})
    assert client.normalize_error(result).get("code") == "EVIDENCE_REQUIRED"
    assert client.read_trace("trace-not-public") == []


def test_query_results_are_snapshot_bound_and_repeatable(client):
    seed = client.call("search_nodes", {**_context(), "query_text": "timeout close", "terms": ["timeout"], "limit": 10})
    assert not client.normalize_error(seed), seed
    context = seed.get("execution_context", {})
    assert context.get("repository_id") == REPO
    assert context.get("snapshot_id")
    first = client.call("search_nodes", {**_context(context["snapshot_id"]), "terms": ["timeout"], "limit": 10})
    second = client.call("search_nodes", {**_context(context["snapshot_id"]), "terms": ["timeout"], "limit": 10})
    client.assert_same_snapshot(first, context["snapshot_id"])
    client.assert_same_snapshot(second, context["snapshot_id"])
    first.pop("execution_context", None)
    second.pop("execution_context", None)
    first.pop("request_id", None)
    second.pop("request_id", None)
    assert first == second


@pytest.mark.parametrize("tool,payload", [
    ("search_nodes", {"terms": ["timeout"], "limit": 10}),
    ("semantic_term_search", {"terms": ["timeout"], "limit": 10}),
    ("traverse_graph", {"start_node_ids": ["missing"], "depth": 1}),
    ("find_paths", {"start_node_ids": ["missing"], "target_node_ids": ["missing"]}),
    ("analyze_impact", {"start_node_ids": ["missing"], "direction": "both"}),
    ("code_context_get", {"start_node_ids": ["missing"], "depth": 1}),
])
def test_query_operations_return_structured_empty_or_error(client, tool, payload):
    response = client.call(tool, {**_context(), **payload})
    assert isinstance(response, dict)
    assert "error" in response or any(key in response for key in ("nodes", "matches", "paths", "edges", "results"))


def test_explicit_unknown_snapshot_does_not_fallback_to_active(client):
    response = client.call("get_nodes", {**_context("snapshot-does-not-exist"), "node_ids": ["missing"]})
    assert client.normalize_error(response).get("code") in {"SNAPSHOT_NOT_PUBLISHED", "SNAPSHOT_NOT_FOUND", "NOT_FOUND"}


def test_traversal_budget_and_path_deduplication_are_explicit(client):
    response = client.call("traverse_graph", {**_context(), "start_node_ids": ["missing"], "direction": "both",
                                               "depth": 10, "node_budget": 1, "edge_budget": 1})
    assert isinstance(response, dict)
    if response.get("nodes"):
        assert len({node["node_id"] for node in response["nodes"]}) == len(response["nodes"])
    if response.get("truncated"):
        assert response.get("truncation_reasons") or response.get("truncation_reason")


def test_real_project_is_only_checked_through_public_ingest(tmp_path):
    real_path = Path(r"E:\Download\spring-boot-demo-master\spring-boot-demo-29-1")
    assert real_path.is_dir()
    with QueryTraceHarness(tmp_path / "real-query.db") as client:
        result = client.call("ingest", {"context": {"repository_id": "spring-boot-demo-29-1"},
            "operation_id": "module06-real-ingest", "repository_path": str(real_path),
            "scope": {"paths": ["."]}, "config_version": "module06-v1"})
        assert result.get("status") in {"staging", "accepted", "completed"}, result
        assert result.get("target_commit", "").startswith("content:")


def test_real_project_published_query_is_file_level_only(tmp_path):
    real_path = Path(r"E:\Download\spring-boot-demo-master\spring-boot-demo-29-1")
    with QueryTraceHarness(tmp_path / "real-published-query.db") as client:
        ingest = client.call("ingest", {"context": {"repository_id": "spring-boot-demo-29-1"},
            "operation_id": "module06-real-published-query", "repository_path": str(real_path),
            "scope": {"paths": ["."]}, "config_version": "module06-v1"})
        assert ingest.get("status") == "staging", ingest
        context = {"repository_id": ingest["repository_id"], "target_commit": ingest["target_commit"]}
        published = client.call("publish", {"context": context,
            "operation_id": ingest["operation_id"], "run_id": ingest["run_id"],
            "manifest_id": ingest["manifest_id"], "expected_parent_snapshot_id": None})
        assert published.get("status") == "published", published
        query = client.call("search_nodes", {**context, "snapshot_id": published["snapshot_id"],
            "query_text": "Spring Boot order", "terms": ["order"], "limit": 10})
        assert "error" not in query, query
        assert query["execution_context"]["snapshot_id"] == published["snapshot_id"]
        assert query.get("total", 0) > 0
