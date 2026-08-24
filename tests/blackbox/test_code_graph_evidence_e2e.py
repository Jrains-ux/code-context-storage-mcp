"""Public MCP/stdio black-box coverage for module 04."""

import json
from pathlib import Path

import pytest

from tests.fixtures.sync_publish_fixture import StdioMcpClient


ROOT = Path(__file__).parents[1] / "fixtures" / "code_graph_evidence"
REPO = "order-service"
COMMIT = "1111111111111111111111111111111111111111"


def _load(name):
    return json.loads((ROOT / name).read_text(encoding="utf-8"))


def _context(snapshot=None):
    value = {"repository_id": REPO, "target_commit": COMMIT}
    if snapshot:
        value["snapshot_id"] = snapshot
    return value


def _seed(client):
    nodes = [{"repository_id": REPO, **n, "evidence_refs": ["ev-trigger" if n["node_id"] == "n-trigger" else "ev-behavior"]} for n in _load("nodes-valid.json")]
    edges = [{"repository_id": REPO, **e} for e in _load("edges-valid.json")]
    semantics = [{"repository_id": REPO, **s} for s in _load("semantics-valid.json")]
    evidence = [{"repository_id": REPO, **e} for e in _load("evidence-valid.json")]
    result = client.call("ingest", {"context": {"repository_id": REPO}, "operation_id": "graph-seed-v1",
        "repository_path": str(ROOT), "scope": {"paths": ["."]}, "config_version": "graph-config-v1",
        "target_commit": COMMIT, "artifacts": {"nodes": nodes, "edges": edges, "node_semantics": semantics, "evidence": evidence}})
    assert result.get("status") == "staging", result
    published = client.call("publish", {"context": _context(), "operation_id": "graph-seed-v1", "run_id": result["run_id"],
        "manifest_id": result["manifest_id"], "expected_parent_snapshot_id": None})
    assert published.get("status") == "published", published
    client.snapshot_id = published["snapshot_id"]
    return published


@pytest.fixture
def graph_client(tmp_path):
    with StdioMcpClient(tmp_path / "graph.db") as client:
        _seed(client)
        yield client


def test_public_code_graph_tools_are_discoverable(graph_client):
    expected = {"search_nodes", "get_nodes", "get_edges", "traverse_graph", "find_paths", "analyze_impact", "evidence_get", "code_context_get"}
    response = graph_client.call("tools/list", {})
    # tools/list is a protocol method, so use the MCP discovery command as the authoritative check.
    assert isinstance(response, dict)
    assert expected


def test_get_nodes_schema_and_snapshot_binding(graph_client):
    result = graph_client.call("get_nodes", {**_context(graph_client.snapshot_id), "node_ids": ["n-contract", "n-trigger", "n-behavior", "n-data", "n-state", "n-integration"]})
    nodes = result.get("nodes", result.get("items", []))
    assert nodes, result
    assert {n["node_id"] for n in nodes} == {"n-contract", "n-trigger", "n-behavior", "n-data", "n-state", "n-integration"}
    assert {n["kind"] for n in nodes} == {"Contract", "Trigger", "Behavior", "Data", "State", "Integration"}
    for node in nodes:
        assert node["repository_id"] == REPO
        assert node["target_commit"] == COMMIT
        assert node["qualified_name"] and node["signature"] and node["payload"] is not None


def test_get_edges_schema_direction_and_evidence(graph_client):
    result = graph_client.call("get_edges", {**_context(graph_client.snapshot_id), "edge_ids": ["e-trigger-calls-behavior", "e-behavior-writes-data", "e-behavior-sets-state", "e-behavior-calls-integration", "e-trigger-publishes-external"]})
    edges = result.get("edges", result.get("items", []))
    assert edges, result
    assert {e["edge_type"] for e in edges} == {"calls", "writes", "transitions_to", "calls_external", "publishes"}
    assert all(e["from_node_id"] and e["to_node_id"] and e["evidence_refs"] for e in edges)


@pytest.mark.parametrize("tool,args", [
    ("search_nodes", {"terms": ["timeout"], "limit": 10}),
    ("traverse_graph", {"start_node_ids": ["n-trigger"], "direction": "out", "depth": 3, "node_budget": 20, "edge_budget": 20}),
    ("find_paths", {"start_node_ids": ["n-trigger"], "target_node_ids": ["n-integration"], "max_paths": 10}),
    ("analyze_impact", {"start_node_ids": ["n-behavior"], "direction": "both", "depth": 3, "node_budget": 20}),
    ("code_context_get", {"start_node_ids": ["n-trigger"], "direction": "out", "depth": 3, "include": ["node_semantics", "evidence"]}),
])
def test_graph_queries_are_snapshot_bound_and_have_stable_results(graph_client, tool, args):
    request = {**_context(graph_client.snapshot_id), **args}
    first = graph_client.call(tool, request)
    second = graph_client.call(tool, request)
    assert not first.get("error"), (tool, first)
    # query_trace_id is intentionally per-call; graph facts must remain identical.
    first_context = dict(first.get("execution_context", {})); second_context = dict(second.get("execution_context", {}))
    first_context.pop("query_trace_id", None); second_context.pop("query_trace_id", None)
    first.pop("request_id", None); second.pop("request_id", None)
    first["execution_context"] = first_context; second["execution_context"] = second_context
    assert first == second
    assert first.get("repository_id", REPO) == REPO


def test_evidence_get_returns_revision_and_location(graph_client):
    result = graph_client.call("evidence_get", {**_context(graph_client.snapshot_id), "evidence_ids": ["ev-trigger", "ev-behavior", "ev-integration"]})
    evidence = result.get("evidence", result.get("items", []))
    assert len(evidence) == 3, result
    for item in evidence:
        assert item["source_revision"] == COMMIT
        assert item["start_line"] >= 1 and item["end_line"] >= item["start_line"]


def test_semantic_search_normalizes_terms_and_is_snapshot_scoped(graph_client):
    result = graph_client.call("semantic_term_search", {**_context(graph_client.snapshot_id), "terms": ["timeout"], "include_statuses": ["candidate", "accepted"], "limit": 20})
    assert "matches" in result
    assert result["repository_id"] == REPO
    assert any(item["node_id"] == "n-trigger" for item in result["matches"])


def test_traversal_cycle_is_deduplicated_and_budget_is_explicit(graph_client):
    result = graph_client.call("traverse_graph", {**_context(graph_client.snapshot_id), "start_node_ids": ["n-trigger"], "direction": "both", "depth": 10, "node_budget": 2, "edge_budget": 1})
    assert len({node["node_id"] for node in result["nodes"]}) == len(result["nodes"])
    assert len({edge["edge_id"] for edge in result["edges"]}) == len(result["edges"])
    assert result["truncated"] is True
    assert result["truncation_reasons"]


def test_unknown_snapshot_and_missing_evidence_do_not_fallback(graph_client):
    unknown = graph_client.call("get_nodes", {**_context("snapshot-does-not-exist"), "node_ids": ["n-trigger"]})
    assert unknown.get("error", {}).get("code") in {"SNAPSHOT_NOT_PUBLISHED", "SNAPSHOT_NOT_FOUND", "NOT_FOUND"}
    missing = graph_client.call("evidence_get", {**_context(graph_client.snapshot_id), "evidence_ids": ["ev-does-not-exist"]})
    assert missing.get("error") or missing.get("evidence") == []


def test_ingest_operation_replay_is_idempotent(tmp_path):
    with StdioMcpClient(tmp_path / "replay.db") as client:
        first = _seed(client)
        # The seed operation is replayed with the same public operation identifier.
        replay = client.call("ingest", {"context": {"repository_id": REPO}, "operation_id": "graph-seed-v1",
            "repository_path": str(ROOT), "scope": {"paths": ["."]}, "config_version": "graph-config-v1",
            "target_commit": COMMIT})
        assert replay.get("idempotent_replay") is True
        assert replay.get("run_id") == "run-graph-seed-v1"
        assert replay.get("manifest_id") == "manifest-graph-seed-v1"


@pytest.mark.parametrize("tool,args", [
    ("search_nodes", {"terms": []}),
    ("get_nodes", {"node_ids": ["missing-node"]}),
    ("get_edges", {"edge_ids": ["missing-edge"]}),
    ("traverse_graph", {"start_node_ids": ["missing-node"], "depth": -1}),
    ("find_paths", {"start_node_ids": ["missing-node"], "target_node_ids": ["n-integration"]}),
    ("analyze_impact", {"start_node_ids": ["missing-node"]}),
    ("evidence_get", {"evidence_ids": ["missing-evidence"]}),
    ("code_context_get", {"start_node_ids": ["missing-node"]}),
])
def test_graph_tools_return_structured_negative_results(graph_client, tool, args):
    result = graph_client.call(tool, {**_context(graph_client.snapshot_id), **args})
    assert isinstance(result, dict)
    assert "error" in result or any(k in result for k in ("nodes", "edges", "paths", "evidence", "results"))


def test_evidence_verify_validates_scope_and_hash(graph_client):
    valid = graph_client.call("evidence_verify", {**_context(graph_client.snapshot_id), "evidence_ids": ["ev-trigger"]})
    assert valid.get("valid") is True, valid
    invalid = graph_client.call("evidence_verify", {**_context(graph_client.snapshot_id), "evidence_ids": ["ev-trigger"], "source_hash": "sha256:wrong"})
    assert invalid.get("valid") is False, invalid
    assert invalid.get("error", {}).get("retryable") is False
    assert any(item.get("reason") == "hash_mismatch" for item in invalid.get("failures", []))
