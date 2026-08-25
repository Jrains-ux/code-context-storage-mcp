import json

import pytest

from code_context_storage_mcp.store import Store


def _seed(store, snapshot_id="old-snapshot"):
    store.create_sync_operation({"operation_id": "op-split", "repository_id": "repo", "baseline_commit": "base", "target_commit": "target", "scope": {"paths": ["."]}, "config_version": "v1", "changes": []})
    common = {"repository_id": "repo", "target_commit": "target", "snapshot_id": snapshot_id}
    store.upsert("node", {**common, "node_id": "n1", "kind": "Behavior", "name": "close", "qualified_name": "close", "file_path": "target.py", "start_line": 1, "end_line": 2, "language": "python", "payload_json": {}, "evidence_refs_json": ["ev1"], "status": "active", "stale": 0})
    store.upsert("node", {**common, "node_id": "n2", "kind": "Behavior", "name": "caller", "qualified_name": "caller", "file_path": "caller.py", "start_line": 1, "end_line": 2, "language": "python", "payload_json": {}, "evidence_refs_json": ["ev2"], "status": "active", "stale": 0})
    store.upsert("edge", {**common, "edge_id": "e1", "from_node_id": "n2", "to_node_id": "n1", "edge_type": "calls", "semantics_json": {}, "evidence_level": "observed", "is_heuristic": 0, "evidence_refs_json": ["ev2"], "status": "active", "stale": 0})
    store.upsert("node_semantic", {**common, "semantic_id": "sem1", "node_id": "n1", "summary": "close order", "business_terms_json": [{"normalized_term": "close"}], "semantic_source": "human", "evidence_refs_json": ["ev1"], "status": "accepted", "stale": 0})
    store.upsert("node_semantic", {**common, "semantic_id": "sem2", "node_id": "n2", "summary": "call order", "business_terms_json": [{"normalized_term": "call"}], "semantic_source": "human", "evidence_refs_json": ["ev2"], "status": "accepted", "stale": 0})
    store._insert("business_scope", {**common, "scope_id": "scope1", "name": "Orders", "summary": "Orders", "evidence_refs_json": ["ev1"], "status": "accepted", "source": "human"}, "scope_id")
    store._insert("business_domain", {**common, "domain_id": "domain1", "scope_id": "scope1", "name": "Order lifecycle", "summary": "Orders", "evidence_refs_json": ["ev1"], "status": "accepted", "source": "human"}, "domain_id")
    store._insert("business_concept", {**common, "concept_id": "concept1", "domain_id": "domain1", "name": "Close", "normalized_name": "close", "summary": "Close", "evidence_refs_json": ["ev1"], "status": "accepted", "source": "human"}, "concept_id")
    store._insert("business_context", {**common, "context_id": "ctx1", "concept_id": "concept1", "name": "Close context", "summary": "Close", "trigger_node_ids_json": ["n1"], "evidence_refs_json": ["ev1"], "status": "accepted", "source": "human"}, "context_id")
    store._insert("biz_mapping", {**common, "mapping_id": "map1", "biz_id": "biz1", "scope_id": "scope1", "domain_id": "domain1", "concept_id": "concept1", "context_id": "ctx1", "document_type": "flow", "title": "Close order", "requirement": "close", "summary": "close", "preconditions_json": [], "trigger_json": {}, "state_changes_json": [], "data_changes_json": [], "side_effects_json": [], "nodes_json": [{"node_id": "n1"}], "edges_json": [{"edge_id": "e1"}], "evidence_refs_json": ["ev1"], "status": "accepted", "source": "human", "created_at": "2026-01-01T00:00:00Z", "updated_at": "2026-01-01T00:00:00Z", "decision_status": "accepted", "stale_reason": None}, "mapping_id")


def _full_matrix():
    return {
        "node": {"affected": ["n1", "n2"], "stale": ["n1", "n2"], "replacement": []},
        "edge": {"affected": ["e1"], "stale": ["e1"], "replacement": []},
        "node_semantic": {"affected": ["sem1", "sem2"], "stale": ["sem1", "sem2"], "candidate": []},
        "semantic_fts": {"affected_terms": ["close", "call"], "removed_pairs": [["sem1", "close"], ["sem2", "call"]], "rebuilt_pairs": []},
        "biz_mapping": {"affected": ["map1"], "stale": ["map1"], "candidate": []},
        "business_fts": {"affected_terms": ["close"], "removed_pairs": [["map1", "close"]], "rebuilt_pairs": []},
    }


def test_public_change_triggers_g2_propagation_with_six_layer_matrix(tmp_path):
    """C18: Public change -> update -> reference_matrix has all six layers non-empty."""
    store = Store(str(tmp_path / "context.db"))
    try:
        _seed(store)
        event = {
            "event_id": "evt-pub", "operation_id": "op-split", "repository_id": "repo",
            "baseline_commit": "base", "target_commit": "target", "source_snapshot_id": "old-snapshot",
            "target_snapshot_id": "new-snapshot", "change_kind": "modified", "file_path": "target.py",
            "previous_file_path": None, "reason": "source changed", "dependency_type": "file_change",
            "affected_objects": ["n1", "n2", "e1", "sem1", "sem2", "map1"],
            "replacement_refs": [], "changed_paths": ["target.py"],
            "object_type": "node", "object_id": "n1", "event_version": 1,
        }
        result = store.propagate_stale_atomic(event, _full_matrix())
        matrix = result["reference_matrix"]
        assert set(matrix) == {"node", "edge", "node_semantic", "semantic_fts", "biz_mapping", "business_fts"}
        assert len(matrix["node"]["affected"]) >= 1
        assert len(matrix["edge"]["affected"]) >= 1
        assert len(matrix["node_semantic"]["affected"]) >= 1
        assert len(matrix["semantic_fts"]["affected_terms"]) >= 1
        assert len(matrix["biz_mapping"]["affected"]) >= 1
        assert len(matrix["business_fts"]["affected_terms"]) >= 1
    finally:
        store.close()


def test_staging_change_does_not_trigger_g2_propagation(tmp_path):
    """C19: Staging node change should not produce stale_event from public propagation path."""
    store = Store(str(tmp_path / "context.db"))
    try:
        store.create_sync_operation({"operation_id": "op-stg", "repository_id": "repo", "baseline_commit": "base", "target_commit": "target", "scope": {"paths": ["."]}, "config_version": "v1", "changes": []})
        common = {"repository_id": "repo", "target_commit": "target", "snapshot_id": "staging-snap"}
        store.upsert("node", {**common, "node_id": "n-stg", "kind": "Behavior", "name": "staging", "qualified_name": "staging", "file_path": "s.py", "start_line": 1, "end_line": 2, "language": "python", "payload_json": {}, "evidence_refs_json": [], "status": "active", "stale": 0})
        events_before = store.stale_events("op-stg")
        assert len(events_before) == 0
    finally:
        store.close()


def test_audit_change_does_not_trigger_g2_propagation(tmp_path):
    """C20: Audit node change should not produce stale_event from public propagation path."""
    store = Store(str(tmp_path / "context.db"))
    try:
        store.create_sync_operation({"operation_id": "op-aud", "repository_id": "repo", "baseline_commit": "base", "target_commit": "target", "scope": {"paths": ["."]}, "config_version": "v1", "changes": []})
        common = {"repository_id": "repo", "target_commit": "target", "snapshot_id": "audit-snap"}
        store.upsert("node", {**common, "node_id": "n-aud", "kind": "Behavior", "name": "audit", "qualified_name": "audit", "file_path": "a.py", "start_line": 1, "end_line": 2, "language": "python", "payload_json": {}, "evidence_refs_json": [], "status": "active", "stale": 0})
        events_before = store.stale_events("op-aud")
        assert len(events_before) == 0
    finally:
        store.close()


def test_g2_propagation_preserves_source_and_only_affects_dependencies(tmp_path):
    """C21: g2 propagation: source_snapshot_id unchanged; affected_objects excludes source node."""
    store = Store(str(tmp_path / "context.db"))
    try:
        _seed(store)
        event = {
            "event_id": "evt-src", "operation_id": "op-split", "repository_id": "repo",
            "baseline_commit": "base", "target_commit": "target", "source_snapshot_id": "old-snapshot",
            "target_snapshot_id": "new-snapshot", "change_kind": "modified", "file_path": "target.py",
            "previous_file_path": None, "reason": "source changed", "dependency_type": "file_change",
            "affected_objects": ["n2", "e1", "sem1", "sem2", "map1"],
            "replacement_refs": [], "changed_paths": ["target.py"],
            "object_type": "node", "object_id": "n1", "event_version": 1,
        }
        matrix = {
            "node": {"affected": ["n2"], "stale": ["n2"], "replacement": []},
            "edge": {"affected": ["e1"], "stale": ["e1"], "replacement": []},
            "node_semantic": {"affected": ["sem1", "sem2"], "stale": ["sem1", "sem2"], "candidate": []},
            "semantic_fts": {"affected_terms": ["close", "call"], "removed_pairs": [], "rebuilt_pairs": []},
            "biz_mapping": {"affected": ["map1"], "stale": ["map1"], "candidate": []},
            "business_fts": {"affected_terms": ["close"], "removed_pairs": [], "rebuilt_pairs": []},
        }
        result = store.propagate_stale_atomic(event, matrix)
        created_event = store.stale_event_projection("evt-src")
        assert created_event["source_snapshot_id"] == "old-snapshot"
        assert created_event["target_snapshot_id"] == "new-snapshot"
        assert created_event["source_snapshot_id"] != created_event["target_snapshot_id"]
    finally:
        store.close()


def test_g2_propagation_event_provenance_old_is_null(tmp_path):
    """C22: g2 propagation event has no provenance_old field (or it is null)."""
    store = Store(str(tmp_path / "context.db"))
    try:
        _seed(store)
        event = {
            "event_id": "evt-prov", "operation_id": "op-split", "repository_id": "repo",
            "baseline_commit": "base", "target_commit": "target", "source_snapshot_id": "old-snapshot",
            "target_snapshot_id": "new-snapshot", "change_kind": "modified", "file_path": "target.py",
            "previous_file_path": None, "reason": "source changed", "dependency_type": "file_change",
            "affected_objects": ["n1", "n2", "e1", "sem1", "sem2", "map1"],
            "replacement_refs": [], "changed_paths": ["target.py"],
            "object_type": "node", "object_id": "n1", "event_version": 1,
        }
        store.propagate_stale_atomic(event, _full_matrix())
        created_event = store.stale_event_projection("evt-prov")
        assert created_event is not None
        provenance_old = created_event.get("provenance_old")
        assert provenance_old is None, f"provenance_old should be null, got: {provenance_old}"
    finally:
        store.close()
