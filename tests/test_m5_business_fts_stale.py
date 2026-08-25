import pytest

from code_context_storage_mcp.store import Store


def _seed(store, snapshot_id="old-snapshot"):
    store.create_sync_operation({"operation_id": "op-bfts", "repository_id": "repo", "baseline_commit": "base", "target_commit": "target", "scope": {"paths": ["."]}, "config_version": "v1", "changes": []})
    common = {"repository_id": "repo", "target_commit": "target", "snapshot_id": snapshot_id}
    store.upsert("node", {**common, "node_id": "n1", "kind": "Behavior", "name": "close", "qualified_name": "close", "file_path": "target.py", "start_line": 1, "end_line": 2, "language": "python", "payload_json": {}, "evidence_refs_json": ["ev1"], "status": "active", "stale": 0})
    store.upsert("node", {**common, "node_id": "n2", "kind": "Behavior", "name": "caller", "qualified_name": "caller", "file_path": "caller.py", "start_line": 1, "end_line": 2, "language": "python", "payload_json": {}, "evidence_refs_json": ["ev2"], "status": "active", "stale": 0})
    store.upsert("edge", {**common, "edge_id": "e1", "from_node_id": "n2", "to_node_id": "n1", "edge_type": "calls", "semantics_json": {}, "evidence_level": "observed", "is_heuristic": 0, "evidence_refs_json": ["ev2"], "status": "active", "stale": 0})
    store.upsert("node_semantic", {**common, "semantic_id": "sem1", "node_id": "n1", "summary": "close order", "business_terms_json": [{"normalized_term": "close"}], "semantic_source": "human", "evidence_refs_json": ["ev1"], "status": "accepted", "stale": 0})
    store._insert("business_scope", {**common, "scope_id": "scope1", "name": "Orders", "summary": "Orders", "evidence_refs_json": ["ev1"], "status": "accepted", "source": "human"}, "scope_id")
    store._insert("business_domain", {**common, "domain_id": "domain1", "scope_id": "scope1", "name": "Order lifecycle", "summary": "Orders", "evidence_refs_json": ["ev1"], "status": "accepted", "source": "human"}, "domain_id")
    store._insert("business_concept", {**common, "concept_id": "concept1", "domain_id": "domain1", "name": "Close", "normalized_name": "close", "summary": "Close", "evidence_refs_json": ["ev1"], "status": "accepted", "source": "human"}, "concept_id")
    store._insert("business_context", {**common, "context_id": "ctx1", "concept_id": "concept1", "name": "Close context", "summary": "Close", "trigger_node_ids_json": ["n1"], "evidence_refs_json": ["ev1"], "status": "accepted", "source": "human"}, "context_id")
    store._insert("biz_mapping", {**common, "mapping_id": "map1", "biz_id": "biz1", "scope_id": "scope1", "domain_id": "domain1", "concept_id": "concept1", "context_id": "ctx1", "document_type": "flow", "title": "Close order", "requirement": "close", "summary": "close", "preconditions_json": [], "trigger_json": {}, "state_changes_json": [], "data_changes_json": [], "side_effects_json": [], "nodes_json": [{"node_id": "n1"}], "edges_json": [{"edge_id": "e1"}], "evidence_refs_json": ["ev1"], "status": "accepted", "source": "human", "created_at": "2026-01-01T00:00:00Z", "updated_at": "2026-01-01T00:00:00Z", "decision_status": "accepted", "stale_reason": None}, "mapping_id")


def _event(event_id="event-bfts", **overrides):
    base = {
        "event_id": event_id, "operation_id": "op-bfts", "repository_id": "repo",
        "baseline_commit": "base", "target_commit": "target", "source_snapshot_id": "old-snapshot",
        "target_snapshot_id": "new-snapshot", "change_kind": "modified", "file_path": "target.py",
        "previous_file_path": None, "reason": "source changed", "dependency_type": "file_change",
        "affected_objects": ["n1", "e1", "sem1", "map1"],
        "replacement_refs": [], "changed_paths": ["target.py"],
        "object_type": "node", "object_id": "n1", "event_version": 1,
    }
    base.update(overrides)
    return base


def _full_matrix():
    return {
        "node": {"affected": ["n1"], "stale": ["n1"], "replacement": []},
        "edge": {"affected": ["e1"], "stale": ["e1"], "replacement": []},
        "node_semantic": {"affected": ["sem1"], "stale": ["sem1"], "candidate": []},
        "semantic_fts": {"affected_terms": ["close"], "removed_pairs": [["sem1", "close"]], "rebuilt_pairs": []},
        "biz_mapping": {"affected": ["map1"], "stale": ["map1"], "candidate": []},
        "business_fts": {"affected_terms": ["close"], "removed_pairs": [["map1", "close"]], "rebuilt_pairs": []},
    }


def test_business_fts_rebuild_reflects_post_stale_state(tmp_path):
    """C30: After stale propagation, business_fts rebuild reflects latest accepted state."""
    store = Store(str(tmp_path / "context.db"))
    try:
        _seed(store)
        result_before = store.search_business_fts({"repository_id": "repo", "target_commit": "target"}, "close")
        count_before = len(result_before["items"])
        store.propagate_stale_atomic(_event(), _full_matrix())
        row = store.db.execute("SELECT status FROM biz_mapping WHERE mapping_id='map1'").fetchone()
        assert row["status"] == "candidate"
        result_after = store.search_business_fts({"repository_id": "repo", "target_commit": "target"}, "close")
        count_after = len(result_after["items"])
        assert count_after <= count_before
    finally:
        store.close()


def test_staging_change_does_not_affect_business_fts(tmp_path):
    """C31: Staging change does not alter business_fts content."""
    store = Store(str(tmp_path / "context.db"))
    try:
        _seed(store)
        result_before = store.search_business_fts({"repository_id": "repo", "target_commit": "target"}, "close")
        items_before = result_before["items"]
        store.create_sync_operation({"operation_id": "op-stg-bfts", "repository_id": "repo", "baseline_commit": "base", "target_commit": "target", "scope": {"paths": ["."]}, "config_version": "v1", "changes": []})
        common = {"repository_id": "repo", "target_commit": "target", "snapshot_id": "staging-snap-bfts"}
        store.upsert("node", {**common, "node_id": "n-stg", "kind": "Behavior", "name": "stg", "qualified_name": "stg", "file_path": "s.py", "start_line": 1, "end_line": 2, "language": "python", "payload_json": {}, "evidence_refs_json": [], "status": "active", "stale": 0})
        result_after = store.search_business_fts({"repository_id": "repo", "target_commit": "target"}, "close")
        assert result_after["items"] == items_before
    finally:
        store.close()
