import hashlib
import json

import pytest

from code_context_storage_mcp.store import Store


REQUIRED_STALE_EVENT_FIELDS = (
    'event_id', 'operation_id', 'repository_id', 'baseline_commit', 'target_commit',
    'source_snapshot_id', 'target_snapshot_id', 'change_kind', 'file_path',
    'previous_file_path', 'reason', 'dependency_type', 'changed_paths',
    'replacement_refs', 'affected_objects', 'fingerprint', 'object_type', 'object_id',
    'event_version',
)


def _seed(store, snapshot_id="old-snapshot"):
    store.create_sync_operation({"operation_id": "op-audit", "repository_id": "repo", "baseline_commit": "base", "target_commit": "target", "scope": {"paths": ["."]}, "config_version": "v1", "changes": []})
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


def _event(event_id="event-1", operation_id="op-audit", **overrides):
    base = {
        "event_id": event_id, "operation_id": operation_id, "repository_id": "repo",
        "baseline_commit": "base", "target_commit": "target", "source_snapshot_id": "old-snapshot",
        "target_snapshot_id": "new-snapshot", "change_kind": "renamed", "file_path": "new.py",
        "previous_file_path": "old.py", "reason": "source changed", "dependency_type": "file_change",
        "affected_objects": ["n1", "e1", "sem1", "map1"],
        "replacement_refs": [{"file_path": "new.py", "source_hash": "hash-new"}],
        "changed_paths": ["old.py", "new.py"],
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


def test_stale_event_projection_has_all_fields(tmp_path):
    """C03: stale_event_projection returns dict with all 19 required fields."""
    store = Store(str(tmp_path / "context.db"))
    try:
        _seed(store)
        store.propagate_stale_atomic(_event(), _full_matrix())
        event = store.stale_event_projection("event-1")
        assert event is not None
        for field in REQUIRED_STALE_EVENT_FIELDS:
            assert field in event, f"Missing required field: {field}"
        assert event["event_id"] == "event-1"
        assert event["operation_id"] == "op-audit"
        assert event["repository_id"] == "repo"
        assert isinstance(event["fingerprint"], str) and len(event["fingerprint"]) == 64
        assert isinstance(event["changed_paths"], list)
        assert isinstance(event["replacement_refs"], list)
        assert isinstance(event["affected_objects"], list)
    finally:
        store.close()


def test_stale_events_by_operation_id_returns_complete_chain(tmp_path):
    """C07: Two updates produce two stale_events; query returns both in order."""
    store = Store(str(tmp_path / "context.db"))
    try:
        _seed(store)
        store.propagate_stale_atomic(_event(event_id="evt-a"), _full_matrix())
        store.propagate_stale_atomic(_event(event_id="evt-b", file_path="b.py", previous_file_path="old2.py",
                                            changed_paths=["old2.py", "b.py"],
                                            affected_objects=["n1", "e1", "sem1", "map1"]), _full_matrix())
        events = store.stale_events("op-audit")
        assert len(events) == 2
        assert events[0]["event_id"] == "evt-a"
        assert events[1]["event_id"] == "evt-b"
        for ev in events:
            assert ev["operation_id"] == "op-audit"
    finally:
        store.close()


def test_multiple_updates_produce_unique_stable_fingerprints(tmp_path):
    """C08: Three different updates produce 3 events with unique SHA256 fingerprints."""
    store = Store(str(tmp_path / "context.db"))
    try:
        _seed(store)
        fingerprints = set()
        for i in range(3):
            ev = _event(event_id=f"evt-{i}", file_path=f"f{i}.py", previous_file_path=f"old{i}.py",
                        changed_paths=[f"old{i}.py", f"f{i}.py"],
                        affected_objects=["n1", "e1", "sem1", "map1"])
            store.propagate_stale_atomic(ev, _full_matrix())
            event = store.stale_event_projection(f"evt-{i}")
            assert event is not None
            fp = event["fingerprint"]
            assert len(fp) == 64, f"Fingerprint not SHA256: {fp}"
            assert all(c in '0123456789abcdef' for c in fp), f"Non-hex fingerprint: {fp}"
            fingerprints.add(fp)
        assert len(fingerprints) == 3, "Fingerprints are not unique"
    finally:
        store.close()
