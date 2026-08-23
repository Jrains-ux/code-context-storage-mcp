import pytest

from code_context_storage_mcp.server import handle
from code_context_storage_mcp.store import Store
from code_context_storage_mcp.validators import ValidationError


def update_arguments(**overrides):
    return {
        "context": {"repository_id": "repo", "target_commit": "target"},
        "operation_id": "sync-1",
        "baseline_commit": "base",
        "target_commit": "target",
        "changes": [{"status": "A", "path": "new.py"}],
        "scope": {"paths": ["."]},
        "config_version": "v1",
    } | overrides


def test_publish_rejects_added_file_without_analysis_artifact(tmp_path):
    store = Store(str(tmp_path / "sync.db"))
    try:
        handle(store, "update", update_arguments())
        with pytest.raises(ValidationError) as exc:
            handle(store, "publish", {
                "context": {"repository_id": "repo", "target_commit": "target"},
                "operation_id": "sync-1",
            })
        assert exc.value.code == "SYNC_GATE_BLOCKED"
    finally:
        store.close()


def test_coverage_is_reported_per_dimension_for_this_run(tmp_path):
    store = Store(str(tmp_path / "sync.db"))
    try:
        handle(store, "update", update_arguments())
        result = handle(store, "check_coverage", {
            "context": {"repository_id": "repo", "target_commit": "target"},
            "operation_id": "sync-1",
        })
        assert set(result["coverage"]) == {
            "files", "nodes", "edges", "semantics", "evidence", "mappings"
        }
        assert all(isinstance(value, dict) for value in result["coverage"].values())
        assert result["coverage"]["files"]["expected"] == 1
        assert result["coverage"]["files"]["completed"] == 0
    finally:
        store.close()


def test_publish_snapshot_cas_rejects_wrong_parent_without_mutation(tmp_path):
    store = Store(str(tmp_path / "sync.db"))
    try:
        handle(store, "update", update_arguments())
        run = store.analysis_run_for_operation("sync-1")
        store.update_analysis_run(run["run_id"], "running", "indexing", {})
        store.update_analysis_run(run["run_id"], "completed", "validated", {})
        item = {
            "artifact_id": "file-new.py", "artifact_type": "file", "object_id": "new.py",
            "file_path": "new.py", "status": "completed", "source_revision": "target",
        }
        store.create_artifact_manifest({
            "manifest_id": "manifest-1", "run_id": run["run_id"], "repository_id": "repo",
            "target_commit": "target", "scope": {"paths": ["."]}, "config_version": "v1",
            "status": "completed", "manifest_hash": "hash-1",
        }, [item])
        store.create_snapshot_catalog({
            "snapshot_id": "snapshot-1", "manifest_id": "manifest-1", "operation_id": "sync-1",
            "repository_id": "repo", "target_commit": "target", "status": "staging",
            "parent_snapshot_id": None, "artifact_hash": "hash-1", "metadata": {},
        })
        with pytest.raises(ValidationError) as exc:
            store.publish_snapshot("snapshot-1", "repo", "wrong-parent")
        assert exc.value.code == "SNAPSHOT_PARENT_MISMATCH"
        assert store.active_snapshot("repo") is None
        assert store.snapshot_catalog("snapshot-1")["status"] == "staging"
    finally:
        store.close()
