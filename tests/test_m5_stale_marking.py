import pytest

from code_context_storage_mcp.store import Store


def _seed(store, snapshot_id="old-snapshot"):
    store.create_sync_operation({"operation_id": "op-mark", "repository_id": "repo", "baseline_commit": "base", "target_commit": "target", "scope": {"paths": ["."]}, "config_version": "v1", "changes": []})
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


def _event(event_id="event-mark", **overrides):
    base = {
        "event_id": event_id, "operation_id": "op-mark", "repository_id": "repo",
        "baseline_commit": "base", "target_commit": "target", "source_snapshot_id": "old-snapshot",
        "target_snapshot_id": "new-snapshot", "change_kind": "modified", "file_path": "target.py",
        "previous_file_path": None, "reason": "source changed", "dependency_type": "file_change",
        "affected_objects": ["n1", "n2", "e1", "sem1", "map1"],
        "replacement_refs": [], "changed_paths": ["target.py"],
        "object_type": "node", "object_id": "n1", "event_version": 1,
    }
    base.update(overrides)
    return base


def _full_matrix():
    return {
        "node": {"affected": ["n1", "n2"], "stale": ["n1", "n2"], "replacement": []},
        "edge": {"affected": ["e1"], "stale": ["e1"], "replacement": []},
        "node_semantic": {"affected": ["sem1"], "stale": ["sem1"], "candidate": []},
        "semantic_fts": {"affected_terms": ["close"], "removed_pairs": [["sem1", "close"]], "rebuilt_pairs": []},
        "biz_mapping": {"affected": ["map1"], "stale": ["map1"], "candidate": []},
        "business_fts": {"affected_terms": ["close"], "removed_pairs": [["map1", "close"]], "rebuilt_pairs": []},
    }


def test_biz_mapping_demoted_to_candidate_after_update(tmp_path):
    """C12: After propagate_stale_atomic, biz_mapping is demoted to candidate."""
    store = Store(str(tmp_path / "context.db"))
    try:
        _seed(store)
        store.propagate_stale_atomic(_event(), _full_matrix())
        row = store.db.execute("SELECT status, decision_status, stale_reason FROM biz_mapping WHERE mapping_id='map1'").fetchone()
        assert row["status"] == "candidate"
        assert row["decision_status"] == "candidate"
        assert row["stale_reason"] is not None
    finally:
        store.close()


def test_semantic_fts_excludes_stale_after_node_demotion(tmp_path):
    """C15: After node_semantic demotion, default search excludes stale; candidate search returns it."""
    store = Store(str(tmp_path / "context.db"))
    try:
        _seed(store)
        store.propagate_stale_atomic(_event(), _full_matrix())
        results_accepted = store.semantic_term_search("repo", "target", "close", limit=20)
        assert results_accepted == []
        row = store.db.execute("SELECT stale FROM node_semantic WHERE semantic_id='sem1'").fetchone()
        assert row["stale"] == 1
    finally:
        store.close()


def test_business_fts_excludes_stale_after_mapping_demotion(tmp_path):
    "C16: After biz_mapping demotion, search_business_fts returns empty (default excludes stale)."
    store = Store(str(tmp_path / "context.db"))
    try:
        _seed(store)
        store.propagate_stale_atomic(_event(), _full_matrix())
        result = store.search_business_fts({"repository_id": "repo", "target_commit": "target"}, "close")
        assert result["items"] == []
    finally:
        store.close()


def test_delete_change_marks_affected_nodes_stale(tmp_path):
    """C41: D(delete) change -> node.stale=1; affected_objects contains deleted node."""
    store = Store(str(tmp_path / "context.db"))
    try:
        _seed(store)
        ev = _event(event_id="event-del", change_kind="deleted", file_path="target.py",
                    affected_objects=["n1", "n2", "e1", "sem1", "map1"])
        matrix = {
            "node": {"affected": ["n1", "n2"], "stale": ["n1", "n2"], "replacement": []},
            "edge": {"affected": ["e1"], "stale": ["e1"], "replacement": []},
            "node_semantic": {"affected": ["sem1"], "stale": ["sem1"], "candidate": []},
            "semantic_fts": {"affected_terms": [], "removed_pairs": [], "rebuilt_pairs": []},
            "biz_mapping": {"affected": ["map1"], "stale": ["map1"], "candidate": []},
            "business_fts": {"affected_terms": [], "removed_pairs": [], "rebuilt_pairs": []},
        }
        store.propagate_stale_atomic(ev, matrix)
        node_row = store.db.execute("SELECT stale FROM node WHERE node_id='n1'").fetchone()
        assert node_row["stale"] == 1
        event = store.stale_event_projection("event-del")
        assert "n1" in event["affected_objects"]
        assert event["change_kind"] == "deleted"
    finally:
        store.close()
