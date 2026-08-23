import pytest

from code_context_storage_mcp.server import handle
from code_context_storage_mcp.store import Store
from code_context_storage_mcp.validators import ValidationError
from tests.fixtures.sync_publish_fixture import complete_manifest


def update_args(operation_id="sync-1"):
    return {"context": {"repository_id": "repo", "target_commit": "target"}, "operation_id": operation_id,
            "baseline_commit": "base", "target_commit": "target", "changes": [{"status": "A", "path": "new.py"}],
            "scope": {"paths": ["."]}, "config_version": "v1"}


def publish_args(store, operation_id="sync-1"):
    manifest, items = complete_manifest(store, operation_id)
    return {"context": {"repository_id": "repo", "target_commit": "target"}, "operation_id": operation_id,
            "run_id": f"run-{operation_id}", "manifest_id": "manifest-1", "manifest": manifest, "items": items,
            "expected_parent_snapshot_id": None}


def test_failed_run_does_not_change_active_snapshot(tmp_path):
    store = Store(str(tmp_path / "db"))
    try:
        handle(store, "update", update_args())
        run = store.analysis_run("run-sync-1")
        store.update_analysis_run(run["run_id"], "running", "indexing", {}, checkpoint="cp-1")
        failed = store.update_analysis_run(run["run_id"], "failed", "failed", {"step": "nodes"}, error={"code": "PARSER_FAILED"}, checkpoint="cp-1")
        assert failed["error"] == {"code": "PARSER_FAILED"}
        assert store.active_snapshot("repo") is None
    finally:
        store.close()


def test_cancelled_run_does_not_change_active_snapshot(tmp_path):
    store = Store(str(tmp_path / "db"))
    try:
        handle(store, "update", update_args())
        run = store.analysis_run("run-sync-1")
        store.update_analysis_run(run["run_id"], "running", "indexing", {})
        store.update_analysis_run(run["run_id"], "cancelled", "cancelled", {}, error={"code": "CANCELLED"})
        assert store.active_snapshot("repo") is None
    finally:
        store.close()


def test_retry_reuses_completed_artifacts(tmp_path):
    store = Store(str(tmp_path / "db"))
    try:
        handle(store, "update", update_args())
        args = publish_args(store)
        first = handle(store, "publish", args)
        assert first["status"] == "published"
        assert store.artifact_manifest("manifest-1")["status"] == "completed"
        assert len(store.artifact_items("manifest-1")) == 5
    finally:
        store.close()


def test_publish_failure_keeps_previous_published_snapshot_readable(tmp_path):
    store = Store(str(tmp_path / "db"))
    try:
        handle(store, "update", update_args())
        first = handle(store, "publish", publish_args(store))
        active = store.active_snapshot("repo")
        with pytest.raises(ValidationError) as exc:
            handle(store, "publish", publish_args(store) | {"expected_parent_snapshot_id": "wrong"})
        assert exc.value.code == "SNAPSHOT_PARENT_MISMATCH"
        assert store.active_snapshot("repo") == active
        assert store.snapshot_catalog(first["snapshot_id"])["status"] == "published"
    finally:
        store.close()
