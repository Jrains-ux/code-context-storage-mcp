from code_context_storage_mcp.services.sync_service import SyncService
from code_context_storage_mcp.server import handle
from code_context_storage_mcp.store import Store


def update(store, changes):
    return handle(store, "update", {
        "context": {"repository_id": "repo", "target_commit": "target"},
        "operation_id": "sync-1", "baseline_commit": "base", "target_commit": "target",
        "changes": changes, "scope": {"paths": ["."]}, "config_version": "v1",
    })


def node(node_id, path):
    return {"node_id": node_id, "repository_id": "repo", "target_commit": "target", "kind": "Behavior", "name": node_id, "qualified_name": node_id, "file_path": path, "start_line": 1, "end_line": 2, "language": "python", "payload": {}, "evidence_refs": [f"ev-{node_id}"]}


def seed(store):
    for node_id, path in (("n1", "changed.py"), ("n2", "dependent.py")):
        store.upsert("node", node(node_id, path))
        store.upsert("evidence", {"evidence_id": f"ev-{node_id}", "repository_id": "repo", "source_revision": "target", "evidence_type": "source_range", "file_path": "changed.py", "start_line": 1, "end_line": 2, "extractor": "test"})
    store.upsert("edge", {"edge_id": "e1", "repository_id": "repo", "target_commit": "target", "from_node_id": "n1", "to_node_id": "n2", "edge_type": "calls", "semantics": {}, "evidence_level": "observed", "is_heuristic": False, "evidence_refs": ["ev-n1"]})
    store.upsert("node_semantic", {"semantic_id": "sem-1", "node_id": "n1", "repository_id": "repo", "target_commit": "target", "summary": "changed", "business_terms": [], "semantic_source": "human", "evidence_refs": ["ev-n1"], "status": "accepted"})


def test_added_file_without_node_is_unresolved(tmp_path):
    store = Store(str(tmp_path / "db"))
    try:
        update(store, [{"status": "A", "path": "new.py"}])
        closure = SyncService(store).impact_closure("sync-1", {"repository_id": "repo", "target_commit": "target"})
        assert closure["files"] == ["new.py"]
        assert closure["unresolved"] == [{"file": "new.py", "reason": "no_analysis_artifact"}]
    finally:
        store.close()


def test_modified_file_collects_graph_and_semantic_dependents(tmp_path):
    store = Store(str(tmp_path / "db"))
    try:
        seed(store)
        update(store, [{"status": "M", "path": "changed.py"}])
        closure = SyncService(store).impact_closure("sync-1", {"repository_id": "repo", "target_commit": "target"})
        assert set(closure["node_ids"]) == {"n1", "n2"}
        assert closure["edge_ids"] == ["e1"]
        assert closure["semantic_ids"] == ["sem-1"]
        assert set(closure["evidence_ids"]) == {"ev-n1", "ev-n2"}
    finally:
        store.close()


def test_deleted_file_marks_old_objects_stale(tmp_path):
    store = Store(str(tmp_path / "db"))
    try:
        seed(store)
        update(store, [{"status": "D", "path": "changed.py"}])
        closure = SyncService(store).impact_closure("sync-1", {"repository_id": "repo", "target_commit": "target"})
        assert "n1" in closure["node_ids"]
        assert store.nodes({"repository_id": "repo", "target_commit": "target"}, ["n1"])[0]["stale"] == 1
    finally:
        store.close()


def test_renamed_file_keeps_previous_path_in_impact_set(tmp_path):
    store = Store(str(tmp_path / "db"))
    try:
        seed(store)
        update(store, [{"status": "R", "path": "new.py", "previous_path": "changed.py"}])
        closure = SyncService(store).impact_closure("sync-1", {"repository_id": "repo", "target_commit": "target"})
        assert closure["files"] == ["new.py"]
        assert closure["previous_files"] == ["changed.py"]
        assert "n1" in closure["node_ids"]
    finally:
        store.close()


def test_public_update_closure_can_read_baseline_without_diagnostic_side_effects(tmp_path):
    store = Store(str(tmp_path / "db"))
    try:
        seed(store)
        update(store, [{"status": "M", "path": "changed.py"}])
        closure = SyncService(store).impact_closure(
            "sync-1", {"repository_id": "repo", "target_commit": "target"},
            record_stale_events=False,
        )
        assert set(closure["node_ids"]) == {"n1", "n2"}
    finally:
        store.close()
