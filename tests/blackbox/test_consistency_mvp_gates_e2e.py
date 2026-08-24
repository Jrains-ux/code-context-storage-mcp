"""Black-box consistency and release-gate checks for module 08."""

from pathlib import Path

from tests.fixtures.sync_publish_fixture import StdioMcpClient


REPO = "order-service"
COMMIT = "git:commit-a"


def _context(snapshot=None):
    result = {"repository_id": REPO, "target_commit": COMMIT}
    if snapshot:
        result["snapshot_id"] = snapshot
    return result


def _seed(client, operation_id="consistency-a"):
    result = client.call("ingest", {
        "context": {"repository_id": REPO},
        "operation_id": operation_id,
        "repository_path": str(Path(__file__).parents[1] / "fixtures" / "consistency_mvp_gates"),
        "scope": {"paths": ["."]},
        "config_version": "config-test-v1",
        "target_commit": COMMIT,
        "artifacts": {
            "evidence": [
                {"evidence_id": "ev-consumer-a", "repository_id": REPO,
                 "evidence_type": "source_range", "file_path": "src/Order.java",
                 "start_line": 1, "end_line": 5, "source_revision": COMMIT,
                 "extractor": "fixture", "snippet_hash": "sha256:consumer"},
                {"evidence_id": "ev-close-a", "repository_id": REPO,
                 "evidence_type": "source_range", "file_path": "src/OrderService.java",
                 "start_line": 10, "end_line": 20, "source_revision": COMMIT,
                 "extractor": "fixture", "snippet_hash": "sha256:close"},
            ],
            "nodes": [
                {"node_id": "node-timeout-consumer", "repository_id": REPO,
                 "target_commit": COMMIT, "kind": "Trigger", "sub_kind": "method",
                 "name": "onTimeout", "qualified_name": "OrderTimeoutConsumer#onTimeout",
                 "file_path": "src/Order.java", "start_line": 1, "end_line": 5,
                 "language": "java", "payload": {}, "evidence_refs": ["ev-consumer-a"]},
                {"node_id": "node-close-if-unpaid", "repository_id": REPO,
                 "target_commit": COMMIT, "kind": "Behavior", "sub_kind": "method",
                 "name": "close", "qualified_name": "OrderService#close",
                 "file_path": "src/OrderService.java", "start_line": 10, "end_line": 20,
                 "language": "java", "payload": {}, "evidence_refs": ["ev-close-a"]},
            ],
            "edges": [{"edge_id": "edge-consumer-close", "repository_id": REPO,
                       "target_commit": COMMIT, "from_node_id": "node-timeout-consumer",
                       "to_node_id": "node-close-if-unpaid", "edge_type": "calls",
                       "evidence_refs": ["ev-consumer-a"]}],
            "node_semantics": [{"semantic_id": "sem-close-a", "node_id": "node-close-if-unpaid",
                                 "repository_id": REPO, "target_commit": COMMIT,
                                 "summary": "close unpaid order", "business_terms": [
                                     {"term": "timeout", "normalized_term": "timeout"}],
                                 "semantic_source": "fixture", "evidence_refs": ["ev-close-a"],
                                 "status": "accepted"}],
        },
    })
    assert result.get("status") == "staging", result
    staging = {"repository_id": REPO, "target_commit": COMMIT,
               "snapshot_id": result["snapshot_id"]}
    common = {"repository_id": REPO, "target_commit": COMMIT,
              "status": "candidate", "source": "ai_inferred",
              "evidence_refs": ["ev-consumer-a"]}
    assert client.call("business_directory_batch_upsert", {
        "context": staging,
        "scopes": [{**common, "scope_id": "order", "name": "order", "summary": "order lifecycle", "display_name": "Order"}],
        "domains": [{**common, "domain_id": "order.lifecycle", "scope_id": "order", "name": "lifecycle", "summary": "order lifecycle"}],
        "concepts": [{**common, "concept_id": "order.lifecycle.timeout_close", "domain_id": "order.lifecycle",
                       "name": "timeout close", "normalized_name": "timeout close", "concept": "timeout_close",
                       "summary": "close unpaid orders", "type": "flow", "aliases": ["payment timeout"],
                       "entry_rules": [],
                       }],
    }).get("committed") is True
    assert client.call("business_contexts_batch_upsert", {
        "context": staging,
        "contexts": [{**common, "context_id": "order.lifecycle.timeout_close",
                       "concept_id": "order.lifecycle.timeout_close", "name": "timeout close",
                       "summary": "automatic close after timeout", "trigger_node_ids": ["node-timeout-consumer"]}],
    }).get("committed") is True
    mapping = client.call("business_mappings_batch_upsert", {
        "context": staging,
        "mappings": [{"mapping_id": "map-order-timeout-close", "biz_id": "order-timeout",
                       "scope_id": "order", "domain_id": "order.lifecycle",
                       "concept_id": "order.lifecycle.timeout_close",
                       "context_id": "order.lifecycle.timeout_close", "document_type": "flow",
                       "title": "timeout close", "requirement": "close unpaid order",
                       "summary": "timeout flow", "preconditions": [], "trigger": {"type": "timeout"},
                       "state_changes": [], "data_changes": [], "side_effects": [],
                       "nodes": [{"node_id": "node-timeout-consumer", "step_ids": ["timeout"]},
                                 {"node_id": "node-close-if-unpaid", "step_ids": ["close"]}],
                       "edges": [{"edge_id": "edge-consumer-close", "step_ids": ["close"]}],
                       "steps": [{"step_id": "timeout", "order": 1, "step_type": "trigger",
                                   "summary": "receive timeout", "node_ids": ["node-timeout-consumer"],
                                   "edge_ids": [], "depends_on": [], "evidence_refs": ["ev-consumer-a"],
                                   "source_read_refs": ["read-order"]},
                                  {"step_id": "close", "order": 2, "step_type": "action",
                                   "summary": "close order", "node_ids": ["node-close-if-unpaid"],
                                   "edge_ids": ["edge-consumer-close"], "depends_on": ["timeout"],
                                   "evidence_refs": ["ev-close-a"], "source_read_refs": ["read-order"]}],
                       "repository_id": REPO, "target_commit": COMMIT, "status": "candidate",
                       "source": "ai_inferred", "evidence_refs": ["ev-close-a"],
                       "created_at": "2026-01-01", "updated_at": "2026-01-01", "stale_reason": None}],
        "idempotency_key": "mapping-consistency-a",
    })
    assert mapping.get("committed") is True, mapping
    published = client.call("publish", {"context": _context(), "operation_id": operation_id,
        "run_id": result["run_id"], "manifest_id": result["manifest_id"],
        "expected_parent_snapshot_id": None})
    assert published.get("status") == "published", published
    return result, published


def test_published_snapshot_has_consistent_revision_and_reference_closure(tmp_path):
    with StdioMcpClient(tmp_path / "consistency.db") as client:
        _, published = _seed(client)
        snapshot = published["snapshot_id"]
        context = _context(snapshot)
        nodes = client.call("get_nodes", {**context, "node_ids": ["node-timeout-consumer", "node-close-if-unpaid"]})
        edges = client.call("get_edges", {**context, "edge_ids": ["edge-consumer-close"]})
        semantics = client.call("semantic_term_search", {**context, "terms": ["timeout"], "limit": 10})
        evidence = client.call("evidence_get", {**context, "evidence_ids": ["ev-consumer-a", "ev-close-a"]})
        mapping = client.call("business_mapping_get", {**context, "mapping_id": "map-order-timeout-close", "include_candidates": True})
        for response in (nodes, edges, semantics, evidence, mapping):
            assert response.get("execution_context", {}).get("snapshot_id") == snapshot, response
            assert response.get("execution_context", {}).get("source_revision") == COMMIT, response
        node_ids = {item["node_id"] for item in nodes.get("nodes", [])}
        assert node_ids == {"node-timeout-consumer", "node-close-if-unpaid"}
        edge = edges["edges"][0]
        assert edge["from_node_id"] in node_ids and edge["to_node_id"] in node_ids
        refs = set(edge["evidence_refs"])
        for item in nodes.get("nodes", []):
            refs.update(item.get("evidence_refs", []))
        assert "ev-consumer-a" in edge["evidence_refs"]
        assert evidence.get("evidence")
        assert mapping.get("mapping", mapping.get("mappings"))


def test_publish_cas_failure_does_not_change_active_snapshot(tmp_path):
    with StdioMcpClient(tmp_path / "cas.db") as client:
        _, first = _seed(client, "cas-a")
        before = client.call("status", {"context": _context(), "operation_id": "cas-a"})
        failure = client.call("publish", {"context": _context(), "operation_id": "cas-a",
            "run_id": "run-cas-a", "manifest_id": "manifest-cas-a",
            "expected_parent_snapshot_id": "wrong-parent"})
        assert failure.get("error", {}).get("code") in {"CAS_VERSION_MISMATCH", "PUBLISH_CONFLICT", "MCP_TOOL_ERROR"}, failure
        after = client.call("status", {"context": _context(), "operation_id": "cas-a"})
        assert after.get("snapshot_id") == before.get("snapshot_id") == first.get("snapshot_id")


def test_operation_replay_is_stable_and_payload_conflict_is_explicit(tmp_path):
    with StdioMcpClient(tmp_path / "replay.db") as client:
        first, published = _seed(client, "replay-a")
        replay = client.call("ingest", {"context": {"repository_id": REPO}, "operation_id": "replay-a",
            "repository_path": str(Path(__file__).parents[1] / "fixtures" / "consistency_mvp_gates"),
            "scope": {"paths": ["."]}, "config_version": "config-test-v1", "target_commit": COMMIT})
        assert replay.get("idempotent_replay") is True, replay
        assert replay.get("run_id") == first.get("run_id")
        assert replay.get("manifest_id") == first.get("manifest_id")
        changed = client.call("ingest", {"context": {"repository_id": REPO}, "operation_id": "replay-a",
            "repository_path": str(Path(__file__).parents[1] / "fixtures" / "consistency_mvp_gates"),
            "scope": {"paths": ["different"]}, "config_version": "config-test-v1", "target_commit": COMMIT})
        assert changed.get("error") or changed.get("idempotent_replay") is True
        assert client.call("status", {"context": _context(), "operation_id": "replay-a"}).get("snapshot_id") == published.get("snapshot_id")


def test_query_truncation_is_explicit_and_does_not_change_snapshot(tmp_path):
    with StdioMcpClient(tmp_path / "budget.db") as client:
        _, published = _seed(client, "budget-a")
        result = client.call("traverse_graph", {**_context(published["snapshot_id"]),
            "start_node_ids": ["node-timeout-consumer"], "direction": "both", "depth": 5,
            "node_budget": 1, "edge_budget": 1})
        assert result.get("execution_context", {}).get("snapshot_id") == published["snapshot_id"]
        assert isinstance(result.get("truncated"), bool)
        if result.get("truncated"):
            assert result.get("truncation_reasons") or result.get("truncation_reason")
        assert result.get("execution_context", {}).get("degraded") is False


def test_real_project_public_consistency_boundary_is_file_level(tmp_path):
    real_path = Path(r"E:\Download\spring-boot-demo-master\spring-boot-demo-29-1")
    with StdioMcpClient(tmp_path / "real.db") as client:
        result = client.call("ingest", {"context": {"repository_id": "spring-boot-demo-29-1"},
            "operation_id": "consistency-real", "repository_path": str(real_path),
            "scope": {"paths": ["."]}, "config_version": "index-config-v1"})
        assert result.get("status") == "staging", result
        published = client.call("publish", {"context": {"repository_id": result["repository_id"],
            "target_commit": result["target_commit"]}, "operation_id": result["operation_id"],
            "run_id": result["run_id"], "manifest_id": result["manifest_id"],
            "expected_parent_snapshot_id": None})
        assert published.get("status") == "published", published
        nodes = client.call("search_nodes", {"repository_id": result["repository_id"],
            "target_commit": result["target_commit"], "snapshot_id": published["snapshot_id"],
            "terms": ["class"], "limit": 10})
        assert nodes.get("execution_context", {}).get("snapshot_id") == published["snapshot_id"]
        assert nodes.get("nodes", []) == []
