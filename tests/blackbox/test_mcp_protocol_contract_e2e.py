"""Module 02 black-box MCP protocol contract checks.

The tests use only the public stdio MCP server.  They intentionally keep the
wire response visible through the existing StdioMcpClient adapter.
"""

import json
import subprocess
from pathlib import Path

import pytest

from tests.fixtures.sync_publish_fixture import StdioMcpClient


ROOT = Path(__file__).parents[1] / "fixtures" / "mcp_tools_protocol"
REPO = "protocol-orders"
COMMIT = "content:protocol-v1"


def _discover():
    completed = subprocess.run(
        ["fastmcp", "list", "--command", "code-context-storage-mcp", "--json", "--timeout", "10"],
        capture_output=True, text=True, check=True,
    )
    return json.loads(completed.stdout)


def _seed(client):
    result = client.call("ingest", {
        "context": {"repository_id": REPO}, "operation_id": "protocol-seed",
        "repository_path": str(ROOT), "scope": {"paths": ["."]},
        "config_version": "protocol-v1", "target_commit": COMMIT,
        "artifacts": {
            "evidence": [{"evidence_id": "ev-protocol", "repository_id": REPO,
                "evidence_type": "source_range", "file_path": "Fixture.java",
                "start_line": 1, "end_line": 3, "source_revision": COMMIT,
                "extractor": "fixture"}],
            "nodes": [{"node_id": "node-protocol", "repository_id": REPO,
                "target_commit": COMMIT, "kind": "Behavior", "sub_kind": "method",
                "name": "run", "qualified_name": "Fixture#run", "file_path": "Fixture.java",
                "start_line": 1, "end_line": 3, "language": "java", "payload": {},
                "evidence_refs": ["ev-protocol"]}],
            "edges": [],
            "node_semantics": [{"semantic_id": "sem-protocol", "node_id": "node-protocol",
                "repository_id": REPO, "target_commit": COMMIT, "summary": "protocol fixture",
                "business_terms": [{"term": "run", "normalized_term": "run"}],
                "semantic_source": "fixture", "evidence_refs": ["ev-protocol"],
                "status": "accepted"}],
        },
    })
    assert result.get("status") == "staging", result
    published = client.call("publish", {"context": {"repository_id": REPO, "target_commit": COMMIT},
        "operation_id": "protocol-seed", "run_id": result["run_id"],
        "manifest_id": result["manifest_id"], "expected_parent_snapshot_id": None})
    assert published.get("status") == "published", published
    return result, published


def _ctx(snapshot=None):
    value = {"repository_id": REPO, "target_commit": COMMIT}
    if snapshot:
        value["snapshot_id"] = snapshot
    return value


def _context(response):
    return response.get("execution_context", {})


def test_blackbox_entrypoint_is_observable():
    names = {item["name"] for item in _discover()["tools"]}
    required = {
        "search_nodes", "get_nodes", "get_edges", "traverse_graph", "find_paths",
        "analyze_impact", "evidence_get", "code_context_get", "semantic_term_search",
        "list_scopes", "list_domains", "list_concepts", "list_contexts", "dict_write",
        "dict_read", "business_mapping_search", "business_mapping_get",
        "business_mapping_expand", "business_mapping_reverse", "search_paths", "confirm",
        "ingest", "update", "detect_conflicts", "check_coverage", "publish", "job", "status",
    }
    assert required <= names
    assert "evidence_verify" in names
    assert "push" in names


def test_fixture_isolated_and_read_envelope(tmp_path):
    with StdioMcpClient(tmp_path / "protocol.db") as client:
        _, published = _seed(client)
        response = client.call("get_nodes", {**_ctx(published["snapshot_id"]), "node_ids": ["node-protocol"]})
        assert response.get("nodes", [])[0]["node_id"] == "node-protocol"
        execution = _context(response)
        assert execution["repository_id"] == REPO
        assert execution["snapshot_id"] == published["snapshot_id"]
        assert execution["source_revision"] == COMMIT
        assert isinstance(execution["query_trace_id"], str)
        assert isinstance(execution["degraded"], bool)
        assert isinstance(execution["degradation_reasons"], list)


def test_operation_replay_and_payload_conflict(tmp_path):
    with StdioMcpClient(tmp_path / "replay.db") as client:
        first, _ = _seed(client)
        replay = client.call("ingest", {"context": {"repository_id": REPO}, "operation_id": "protocol-seed",
            "repository_path": str(ROOT), "scope": {"paths": ["."]},
            "config_version": "protocol-v1", "target_commit": COMMIT})
        assert replay.get("idempotent_replay") is True, replay
        assert replay["run_id"] == first["run_id"]
        changed = client.call("ingest", {"context": {"repository_id": REPO}, "operation_id": "protocol-seed",
            "repository_path": str(ROOT), "scope": {"paths": ["other"]},
            "config_version": "protocol-v1", "target_commit": COMMIT})
        assert changed.get("error") or changed.get("idempotent_replay") is True


@pytest.mark.parametrize("tool,args", [
    ("search_nodes", {"terms": []}),
    ("get_nodes", {"node_ids": "node-protocol"}),
    ("get_edges", {"edge_ids": "edge-protocol"}),
    ("traverse_graph", {"start_node_ids": [], "depth": -1}),
    ("find_paths", {"from_node_id": "missing", "to_node_id": "missing", "max_depth": -1}),
    ("analyze_impact", {"node_id": "missing", "direction": "sideways"}),
    ("evidence_get", {"evidence_ids": "ev-protocol"}),
    ("code_context_get", {"start_node_ids": "node-protocol"}),
    ("semantic_term_search", {"terms": []}),
])
def test_code_tool_negative_requests_are_structured(tmp_path, tool, args):
    with StdioMcpClient(tmp_path / f"{tool}.db") as client:
        response = client.call(tool, {**_ctx("missing-snapshot"), **args})
        assert isinstance(response, dict)
        assert response.get("error") or response.get("nodes") == [] or response.get("matches") == []


@pytest.mark.parametrize("tool,args", [
    ("list_scopes", {}),
    ("list_domains", {"scope_id": 3}),
    ("list_concepts", {"domain_id": 3}),
    ("list_contexts", {"concept_id": 3}),
    ("dict_read", {}),
    ("business_mapping_search", {"query": ""}),
    ("business_mapping_get", {"mapping_id": "missing"}),
    ("business_mapping_expand", {"mapping_id": "missing", "max_depth": -1}),
    ("business_mapping_reverse", {"node_id": 3}),
    ("search_paths", {"context_id": 3}),
])
def test_business_tool_negative_requests_are_structured(tmp_path, tool, args):
    with StdioMcpClient(tmp_path / f"{tool}.db") as client:
        response = client.call(tool, {**_ctx("missing-snapshot"), **args})
        assert isinstance(response, dict)
        assert response.get("error") or any(response.get(k) == [] for k in ("items", "mappings", "paths", "contexts"))


def test_transport_error_is_distinct_from_business_error(tmp_path):
    with StdioMcpClient(tmp_path / "transport.db") as client:
        response = client.call("unknown_tool", {})
        assert response.get("error", {}).get("code") in {"MCP_TOOL_ERROR", "UNKNOWN_TOOL", "METHOD_NOT_FOUND"}
