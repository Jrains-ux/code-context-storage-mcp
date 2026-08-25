import hashlib
import json

import pytest

from code_context_storage_mcp.store import Store
from code_context_storage_mcp.validators import ValidationError


def _seed(store, snapshot_id="old-snapshot"):
    store.create_sync_operation({"operation_id": "op-1", "repository_id": "repo", "baseline_commit": "base", "target_commit": "target", "scope": {"paths": ["."]}, "config_version": "v1", "changes": []})
    common = {"repository_id": "repo", "target_commit": "target", "snapshot_id": snapshot_id}
    store.upsert("node", {**common, "node_id": "n1", "kind": "Behavior", "name": "close", "qualified_name": "close", "file_path": "old.py", "start_line": 1, "end_line": 2, "language": "python", "payload_json": {}, "evidence_refs_json": ["ev1"], "status": "active", "stale": 0})
    store.upsert("node", {**common, "node_id": "n2", "kind": "Behavior", "name": "caller", "qualified_name": "caller", "file_path": "caller.py", "start_line": 1, "end_line": 2, "language": "python", "payload_json": {}, "evidence_refs_json": ["ev2"], "status": "active", "stale": 0})
    store.upsert("edge", {**common, "edge_id": "e1", "from_node_id": "n2", "to_node_id": "n1", "edge_type": "calls", "semantics_json": {}, "evidence_level": "observed", "is_heuristic": 0, "evidence_refs_json": ["ev2"], "status": "active", "stale": 0})
    store.upsert("node_semantic", {**common, "semantic_id": "sem1", "node_id": "n1", "summary": "close order", "business_terms_json": [{"normalized_term": "close"}], "semantic_source": "human", "evidence_refs_json": ["ev1"], "status": "accepted", "stale": 0})
    store._insert("business_scope", {**common, "scope_id": "scope1", "name": "Orders", "summary": "Orders", "evidence_refs_json": ["ev1"], "status": "accepted", "source": "human"}, "scope_id")
    store._insert("business_domain", {**common, "domain_id": "domain1", "scope_id": "scope1", "name": "Order lifecycle", "summary": "Orders", "evidence_refs_json": ["ev1"], "status": "accepted", "source": "human"}, "domain_id")
    store._insert("business_concept", {**common, "concept_id": "concept1", "domain_id": "domain1", "name": "Close", "normalized_name": "close", "summary": "Close", "evidence_refs_json": ["ev1"], "status": "accepted", "source": "human"}, "concept_id")
    store._insert("business_context", {**common, "context_id": "ctx1", "concept_id": "concept1", "name": "Close context", "summary": "Close", "trigger_node_ids_json": ["n1"], "evidence_refs_json": ["ev1"], "status": "accepted", "source": "human"}, "context_id")
    store._insert("biz_mapping", {**common, "mapping_id": "map1", "biz_id": "biz1", "scope_id": "scope1", "domain_id": "domain1", "concept_id": "concept1", "context_id": "ctx1", "document_type": "flow", "title": "Close order", "requirement": "close", "summary": "close", "preconditions_json": [], "trigger_json": {}, "state_changes_json": [], "data_changes_json": [], "side_effects_json": [], "nodes_json": [{"node_id": "n1"}], "edges_json": [{"edge_id": "e1"}], "evidence_refs_json": ["ev1"], "status": "accepted", "source": "human", "created_at": "2026-01-01T00:00:00Z", "updated_at": "2026-01-01T00:00:00Z", "decision_status": "accepted", "stale_reason": None}, "mapping_id")


def _event():
    return {
        "event_id": "event-1", "operation_id": "op-1", "repository_id": "repo",
        "baseline_commit": "base", "target_commit": "target", "source_snapshot_id": "old-snapshot",
        "target_snapshot_id": "new-snapshot", "change_kind": "renamed", "file_path": "new.py",
        "previous_file_path": "old.py", "reason": "source changed", "dependency_type": "file_change",
        "affected_objects": ["n1", "n2", "e1", "sem1", "map1"],
        "replacement_refs": [{"file_path": "new.py", "source_hash": "hash-new"}],
        "changed_paths": ["old.py", "new.py"],
        "object_type": "node", "object_id": "n1", "event_version": 1,
    }


def test_g2_atomic_propagation_has_six_layer_matrix_and_complete_event(tmp_path):
    store = Store(str(tmp_path / "context.db"))
    try:
        _seed(store)
        result = store.propagate_stale_atomic(_event(), {
            "node": {"affected": ["n1", "n2"], "stale": ["n1", "n2"], "replacement": []},
            "edge": {"affected": ["e1"], "stale": ["e1"], "replacement": []},
            "node_semantic": {"affected": ["sem1"], "stale": ["sem1"], "candidate": []},
            "semantic_fts": {"affected_terms": ["close"], "removed_pairs": [["sem1", "close"]], "rebuilt_pairs": []},
            "biz_mapping": {"affected": ["map1"], "stale": ["map1"], "candidate": []},
            "business_fts": {"affected_terms": ["close"], "removed_pairs": [["map1", "close"]], "rebuilt_pairs": []},
        })
        assert set(result["reference_matrix"]) == {"node", "edge", "node_semantic", "semantic_fts", "biz_mapping", "business_fts"}
        event = store.stale_event_projection("event-1")
        assert event["source_snapshot_id"] == "old-snapshot"
        assert event["target_snapshot_id"] == "new-snapshot"
        assert event["affected_objects"] == _event()["affected_objects"]
        projection = json.dumps({k: event.get(k) for k in ('event_id','operation_id','repository_id','baseline_commit','target_commit','source_snapshot_id','target_snapshot_id','object_type','object_id','change_kind','file_path','previous_file_path','reason','dependency_type','changed_paths','affected_objects','replacement_refs','event_version')}, sort_keys=True, separators=(",", ":"))
        assert event["fingerprint"] == hashlib.sha256(projection.encode()).hexdigest()
    finally:
        store.close()


def test_g2_default_reads_exclude_stale_and_old_snapshot_is_trace_only(tmp_path):
    store = Store(str(tmp_path / "context.db"))
    try:
        _seed(store)
        store.propagate_stale_atomic(_event(), {
            "node": {"affected": ["n1"], "stale": ["n1"], "replacement": []}, "edge": {"affected": ["e1"], "stale": ["e1"], "replacement": []},
            "node_semantic": {"affected": ["sem1"], "stale": ["sem1"], "candidate": []}, "semantic_fts": {"affected_terms": ["close"], "removed_pairs": [], "rebuilt_pairs": []},
            "biz_mapping": {"affected": ["map1"], "stale": ["map1"], "candidate": []}, "business_fts": {"affected_terms": ["close"], "removed_pairs": [], "rebuilt_pairs": []},
        })
        assert store.semantic_term_search("repo", "target", "close") == []
        assert store.search_business_fts({"repository_id": "repo", "target_commit": "target"}, "close")["items"] == []
        old = store.nodes({"repository_id": "repo", "target_commit": "target", "snapshot_id": "old-snapshot"}, ["n1"])
        assert old and old[0]["old_evidence_trace_only"] is True
    finally:
        store.close()


def test_g3_invalid_matrix_rolls_back_and_event_is_not_mutable(tmp_path):
    store = Store(str(tmp_path / "context.db"))
    try:
        _seed(store)
        with pytest.raises(ValidationError) as exc:
            store.propagate_stale_atomic(_event(), {"node": {"affected": ["n1"]}})
        assert exc.value.code == "ARTIFACT_CONFLICT"
        assert exc.value.details["reason"] == "REFERENCE_MATRIX_INVALID"
        assert exc.value.details["commit_guarantee"] == "none"
        assert store.stale_event_projection("event-1") is None
        assert store.nodes({"repository_id": "repo", "target_commit": "target"}, ["n1"])[0]["stale"] == 0
    finally:
        store.close()


def test_g2_semantic_index_projection_is_snapshot_isolated(tmp_path):
    store = Store(str(tmp_path / "context.db"))
    try:
        _seed(store)
        event = {**_event(), "baseline_commit": "target", "target_snapshot_id": "new-snapshot"}
        result = store.propagate_stale_atomic(event, {
            "node": {"affected": ["n1"], "stale": ["n1"], "replacement": []},
            "edge": {"affected": ["e1"], "stale": ["e1"], "replacement": []},
            "node_semantic": {"affected": ["sem1"], "stale": ["sem1"], "candidate": []},
            "semantic_fts": {"affected_terms": ["close"], "removed_pairs": [["sem1", "close"]], "rebuilt_pairs": [["sem1", "close"]]},
            "biz_mapping": {"affected": ["map1"], "stale": ["map1"], "candidate": []},
            "business_fts": {"affected_terms": ["close"], "removed_pairs": [["map1", "close"]], "rebuilt_pairs": []},
        })
        derived = result["derived_index_results"]["semantic_fts"]
        assert derived["indexed_entries"] == 1
        assert derived["pairs"] == [{"snapshot_id": "new-snapshot", "semantic_id": "sem1", "normalized_term": "close"}]
        assert store.semantic_term_search("repo", "target", "close", snapshot_id="old-snapshot")
        assert store.semantic_term_search("repo", "target", "close", snapshot_id="new-snapshot")
    finally:
        store.close()
