import json
from pathlib import Path

from tests.fixtures.sync_publish_fixture import StdioMcpClient


FIXTURE = Path(__file__).parents[1] / "fixtures" / "business_catalog_mapping"


def _artifact(node_id, evidence_id, commit="commit-a"):
    return {
        "evidence_id": evidence_id, "repository_id": "order-service", "evidence_type": "source_range",
        "file_path": "src/Order.java", "start_line": 1, "end_line": 5, "source_revision": commit, "extractor": "fixture",
        "node_id": node_id,
    }


def _seed(client, tmp_path):
    catalog = json.loads((FIXTURE / "catalog.json").read_text(encoding="utf-8"))
    ingest = client.call("ingest", {
        "context": {"repository_id": "order-service"}, "operation_id": "catalog-seed",
        "repository_path": str(tmp_path), "scope": {"paths": ["."]}, "config_version": "catalog-v1",
        "target_commit": "commit-a", "artifacts": {
            "evidence": [_artifact("node-timeout", "ev-timeout"), _artifact("node-close", "ev-close")],
            "nodes": [
                {"node_id": "node-timeout", "repository_id": "order-service", "target_commit": "commit-a", "kind": "Behavior", "sub_kind": "method", "name": "onMessage", "qualified_name": "OrderTimeoutConsumer#onMessage", "file_path": "src/Order.java", "start_line": 1, "end_line": 5, "language": "java", "payload": {"declaring_type": "OrderTimeoutConsumer", "parameter_types": [], "return_type": "void"}, "evidence_refs": ["ev-timeout"]},
                {"node_id": "node-close", "repository_id": "order-service", "target_commit": "commit-a", "kind": "Behavior", "sub_kind": "method", "name": "close", "qualified_name": "OrderService#close", "file_path": "src/Order.java", "start_line": 6, "end_line": 10, "language": "java", "payload": {"declaring_type": "OrderService", "parameter_types": [], "return_type": "void"}, "evidence_refs": ["ev-close"]}
            ],
            "edges": [{"edge_id": "edge-timeout-close", "repository_id": "order-service", "target_commit": "commit-a", "from_node_id": "node-timeout", "to_node_id": "node-close", "edge_type": "calls", "evidence_refs": ["ev-timeout"]}]
        }
    })
    staging_context = {"repository_id": "order-service", "target_commit": ingest["target_commit"], "snapshot_id": ingest["snapshot_id"]}
    context = staging_context
    common = {"repository_id": "order-service", "target_commit": ingest["target_commit"], "status": "candidate", "source": "ai_inferred", "evidence_refs": ["ev-timeout"]}
    directory = {"context": context, "scopes": [{**common, **catalog["scope"]}], "domains": [{**common, **catalog["domain"]}], "concepts": [{**common, **catalog["concept"]}]}
    assert client.call("business_directory_batch_upsert", directory)["committed"]
    contexts = [{**common, **item} for item in catalog["contexts"]]
    assert client.call("business_contexts_batch_upsert", {"context": context, "contexts": contexts})["committed"]
    steps = [{"step_id": "timeout", "order": 1, "step_type": "trigger", "summary": "receive timeout", "node_ids": ["node-timeout"], "edge_ids": [], "depends_on": [], "evidence_refs": ["ev-timeout"], "source_read_refs": ["read-order"]}, {"step_id": "close", "order": 2, "step_type": "action", "summary": "close order", "node_ids": ["node-close"], "edge_ids": ["edge-timeout-close"], "depends_on": ["timeout"], "evidence_refs": ["ev-close"], "source_read_refs": ["read-order"]}]
    mapping = {**common, "mapping_id": "mapping-timeout", "biz_id": "order-timeout", "scope_id": "order", "domain_id": "order.lifecycle", "concept_id": "order.lifecycle.timeout_close", "context_id": "unpaid-order-timeout", "document_type": "flow", "title": "timeout close", "requirement": "close unpaid order", "summary": "timeout flow", "preconditions": [], "trigger": {"type": "timeout"}, "steps": steps, "state_changes": [], "data_changes": [], "side_effects": [], "nodes": [{"node_id": "node-timeout", "step_ids": ["timeout"]}, {"node_id": "node-close", "step_ids": ["close"]}], "edges": [{"edge_id": "edge-timeout-close", "step_ids": ["close"]}], "created_at": "2026-01-01", "updated_at": "2026-01-01", "stale_reason": None}
    assert client.call("business_mappings_batch_upsert", {"context": context, "mappings": [mapping], "idempotency_key": "mapping-timeout"})["committed"]
    published = client.call("publish", {"context": {"repository_id": "order-service", "target_commit": ingest["target_commit"]}, "operation_id": "catalog-seed", "run_id": ingest["run_id"], "manifest_id": ingest["manifest_id"], "expected_parent_snapshot_id": None})
    assert "snapshot_id" in published, published
    return {"repository_id": "order-service", "target_commit": ingest["target_commit"], "snapshot_id": published["snapshot_id"]}, mapping


def test_business_catalog_canonical_stdio_flow_and_snapshot_binding(tmp_path):
    with StdioMcpClient(tmp_path / "catalog.db") as client:
        context, mapping = _seed(client, tmp_path)
        scopes = client.call("list_scopes", context)
        assert scopes["scopes"][0]["scope_id"] == "order"
        domains = client.call("list_domains", {**context, "scope_id": "order"})
        assert domains["domains"][0]["domain_id"] == "order.lifecycle"
        concepts = client.call("list_concepts", {**context, "domain_id": "order.lifecycle"})
        assert concepts["concepts"][0]["aliases"] == ["automatic close", "payment timeout"]
        contexts = client.call("list_contexts", {**context, "concept_id": "order.lifecycle.timeout_close"})
        assert {item["context_id"] for item in contexts["contexts"]} == {"unpaid-order-timeout", "manual-order-close", "admin-order-close"}
        found = client.call("business_mapping_search", {**context, "context_id": "unpaid-order-timeout", "include_candidates": True})
        assert found["mappings"][0]["status"] == "candidate"
        got = client.call("business_mapping_get", {**context, "mapping_id": mapping["mapping_id"], "include_candidates": True})
        assert got["mapping"]["steps"][1]["edge_ids"] == ["edge-timeout-close"]
        expanded = client.call("business_mapping_expand", {**context, "mapping_id": mapping["mapping_id"], "include_candidates": True, "max_steps": 1})
        assert len(expanded["mapping"]["steps"]) == 1
        paths = client.call("search_paths", {**context, "context_id": "unpaid-order-timeout"})
        assert paths["mappings"] == []
        confirmed = client.call("confirm", {**context, "mapping_id": mapping["mapping_id"], "expected_version": 1, "status": "accepted", "actor": "reviewer", "evidence_refs": ["ev-timeout"]})
        assert confirmed["new_version"] == 2
        replay = client.call("confirm", {**context, "mapping_id": mapping["mapping_id"], "expected_version": 1, "status": "accepted", "actor": "reviewer", "evidence_refs": ["ev-timeout"]})
        assert "error" in replay or replay.get("new_version") == 2
        assert client.call("business_mapping_search", {**context, "context_id": "unpaid-order-timeout"})["mappings"][0]["status"] == "accepted"


def test_business_catalog_structured_validation_and_isolation(tmp_path):
    with StdioMcpClient(tmp_path / "catalog-errors.db") as client:
        context, _ = _seed(client, tmp_path)
        for tool, args in [("list_domains", context), ("list_concepts", context), ("dict_write", {**context, "entity_type": "bad", "payload": {}}), ("confirm", {**context, "mapping_id": "missing", "expected_version": 1, "status": "accepted", "actor": "x", "evidence_refs": ["missing"]})]:
            result = client.call(tool, args)
            assert "error" in result or result.get("mappings") == []
        missing = client.call("list_scopes", {"repository_id": "other-repository", "target_commit": context["target_commit"], "snapshot_id": context["snapshot_id"]})
        assert missing.get("scopes") == [] or "error" in missing


def test_business_fts_soft_delete_and_confirmation_audit(tmp_path):
    with StdioMcpClient(tmp_path / "catalog-lifecycle.db") as client:
        context, mapping = _seed(client, tmp_path)
        deprecated = client.call("dict_write", {**context, "entity_type": "concept", "action": "deprecated", "payload": {"concept_id": "order.lifecycle.timeout_close"}})
        assert deprecated["status"] == "deprecated"
        rebuilt = client.call("business_fts_rebuild", context)
        assert rebuilt["indexed_entries"] >= 1
        accepted = client.call("confirm", {**context, "mapping_id": mapping["mapping_id"], "expected_version": 1, "status": "accepted", "actor": "reviewer", "evidence_refs": ["ev-timeout"]})
        assert accepted["cas"] is True
        audit = client.call("confirmation_audit", {**context, "mapping_id": mapping["mapping_id"]})
        assert audit["audits"][0]["subject_id"] == mapping["mapping_id"]
