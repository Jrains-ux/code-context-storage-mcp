import json
import pytest
import sqlite3
from code_context_storage_mcp.store import Store


def test_sync_control_plane_has_runs_manifests_snapshots_and_active_pointer(tmp_path):
    store = Store(str(tmp_path / "control-plane.db"))
    try:
        tables = {row[0] for row in store.db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        assert {"analysis_run", "artifact_manifest", "artifact_item", "snapshot_catalog", "active_snapshot", "stale_event"} <= tables
    finally:
        store.close()


def test_business_migration_creates_all_business_tables_and_indexes(tmp_path):
    store = Store(str(tmp_path / "context.db"))
    tables = {
        row[0]
        for row in store.db.execute("SELECT name FROM sqlite_master WHERE type='table'")
    }
    indexes = {
        row[0]
        for row in store.db.execute("SELECT name FROM sqlite_master WHERE type='index'")
    }
    assert {
        "business_scope", "business_domain", "business_concept",
        "business_context", "biz_mapping", "biz_mapping_step",
        "business_coverage",
    } <= tables
    assert {"biz_mapping_context_idx", "biz_mapping_step_mapping_idx"} <= indexes
    store.close()


def business_directory(context):
    common = {"repository_id": context["repository_id"], "target_commit": context["target_commit"], "status": "candidate", "source": "ai_inferred", "evidence_refs": ["ev"]}
    return {
        "scopes": [{**common, "scope_id": "scope-1", "name": "Order", "summary": "Order scope"}],
        "domains": [{**common, "domain_id": "domain-1", "scope_id": "scope-1", "name": "Order", "summary": "Order domain"}],
        "concepts": [{**common, "concept_id": "concept-1", "domain_id": "domain-1", "name": "Close order", "normalized_name": "close_order", "summary": "Close order concept"}],
    }


def business_context(context):
    return {"context_id": "context-1", "concept_id": "concept-1", "repository_id": context["repository_id"], "target_commit": context["target_commit"], "name": "Timeout", "summary": "Timeout context", "trigger_node_ids": ["node-1"], "evidence_refs": ["ev"], "status": "candidate", "source": "ai_inferred"}


def business_mapping(context):
    return {"mapping_id": "mapping-1", "biz_id": "biz-1", "scope_id": "scope-1", "domain_id": "domain-1", "concept_id": "concept-1", "context_id": "context-1", "repository_id": context["repository_id"], "target_commit": context["target_commit"], "document_type": "flow", "title": "Close order", "requirement": "Close unpaid order", "summary": "Close the order", "preconditions": [], "trigger": {}, "steps": [{"step_id": "step-1", "order": 1, "step_type": "trigger", "summary": "Consume timeout", "node_ids": ["node-1"], "edge_ids": ["edge-1"], "depends_on": [], "evidence_refs": ["ev"], "source_read_refs": ["investigation-1"]}], "state_changes": [], "data_changes": [], "side_effects": [], "nodes": [{"node_id": "node-1", "step_ids": ["step-1"]}], "edges": [{"edge_id": "edge-1", "step_ids": ["step-1"]}], "evidence_refs": ["ev"], "status": "candidate", "source": "ai_inferred", "confidence": 0.8, "confirmed_by": None, "created_at": "2026-08-22T10:00:00Z", "updated_at": "2026-08-22T10:00:00Z", "stale_reason": None}

def test_graph_and_index(tmp_path):
    s=Store(str(tmp_path/"db.sqlite"))
    s.upsert("node",{"node_id":"a","repository_id":"r","kind":"Behavior","name":"A","qualified_name":"A","file_path":"A.java","start_line":1,"end_line":2,"language":"java","payload_json":{},"evidence_refs_json":[],"target_commit":"c"})
    s.upsert("node",{"node_id":"b","repository_id":"r","kind":"Data","name":"B","qualified_name":"B","file_path":"B.java","start_line":1,"end_line":2,"language":"java","payload_json":{},"evidence_refs_json":[],"target_commit":"c"})
    s.upsert("edge",{"edge_id":"e","repository_id":"r","from_node_id":"a","to_node_id":"b","edge_type":"reads","semantics_json":{},"evidence_level":"ai_inferred","is_heuristic":True,"evidence_refs_json":[],"target_commit":"c"})
    s.upsert("node_semantic",{"semantic_id":"s","node_id":"a","repository_id":"r","summary":"orders","business_terms_json":[{"normalized_term":"orders"}],"semantic_source":"ai_inferred","evidence_refs_json":[],"status":"accepted","target_commit":"c"})
    fts=s.rebuild_fts("r","c")
    assert fts["indexed_terms"]==1 and fts["indexed_semantics"]==1
    result=s.search("r","orders")[0]
    assert result["node_id"]=="a"
    assert result["semantic_id"]=="s"
    assert result["semantic_status"]=="accepted"
    assert result["semantic_source"]=="ai_inferred"
    assert s.traverse(["a"])[0]["edge_id"]=="e"
    s.close()


def test_business_mapping_is_atomic_and_requires_saved_directory(tmp_path):
    store = Store(str(tmp_path / "context.db"))
    context = {"repository_id": "r", "target_commit": "c"}
    with pytest.raises(sqlite3.IntegrityError):
        store.atomic_business_mappings([business_mapping(context)])
    store.atomic_business_directory(business_directory(context))
    store.atomic_business_contexts([business_context(context)])
    store.atomic_business_mappings([business_mapping(context)])
    saved = store.business_mappings(context)
    assert saved[0]["mapping_id"] == "mapping-1"
    assert saved[0]["steps"][0]["step_id"] == "step-1"
    assert store.edge_ids(context) == set()
    assert store.evidence_ids(context) == set()
    store.close()
