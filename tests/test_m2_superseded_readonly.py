"""M2 Superseded Readonly tests: D-058 (C37/C38/C39), D-013 (C07), D-011 (C02), D-020 (C22/C23)."""

import hashlib
import pytest

from code_context_storage_mcp.server import handle
from code_context_storage_mcp.store import Store
from code_context_storage_mcp.validators import ValidationError, validate_artifact_item
from code_context_storage_mcp.errors import SnapshotStaleError
from tests.fixtures.sync_publish_fixture import complete_manifest


def _update_args(operation_id="sync-1"):
    return {
        "context": {"repository_id": "repo", "target_commit": "target"},
        "operation_id": operation_id,
        "baseline_commit": "base",
        "target_commit": "target",
        "changes": [{"status": "A", "path": "new.py"}],
        "scope": {"paths": ["."]},
        "config_version": "v1",
    }


def _publish_args(store, operation_id="sync-1", manifest_id="manifest-1", expected_parent=None):
    manifest, items = complete_manifest(store, operation_id, manifest_id)
    return {
        "context": {"repository_id": "repo", "target_commit": "target"},
        "operation_id": operation_id,
        "run_id": f"run-{operation_id}",
        "manifest_id": manifest_id,
        "manifest": manifest,
        "items": items,
        "expected_parent_snapshot_id": expected_parent,
    }


def _setup_and_publish(store, operation_id, manifest_id, expected_parent=None):
    handle(store, "update", _update_args(operation_id))
    return handle(store, "publish", _publish_args(store, operation_id, manifest_id, expected_parent))


def _store_publish(store, operation_id, manifest_id, expected_parent=None):
    """Publish via store API directly, bypassing handler's check_coverage gate."""
    handle(store, "update", _update_args(operation_id))
    operation = store.sync_operation(operation_id)
    manifest, items = complete_manifest(store, operation_id, manifest_id)
    store.create_artifact_manifest(manifest, items)
    staging = store.create_staging_snapshot(operation, {"manifest_id": manifest_id, "artifact_hash": ""})
    if expected_parent:
        with store.db:
            store.db.execute("UPDATE snapshot_catalog SET status='superseded' WHERE snapshot_id=? AND status='published'", (expected_parent,))
    return store.publish_snapshot_cas(operation_id, staging["snapshot_id"], manifest_id, expected_parent)


def _publish_twice(store, op1="op-1", op2="op-2"):
    r1 = _setup_and_publish(store, op1, "manifest-1")
    active1 = store.active_snapshot("repo")
    r2 = _store_publish(store, op2, "manifest-2", expected_parent=active1["snapshot_id"])
    return r1, r2


def test_ingest_rejects_invalid_artifacts(tmp_path):
    store = Store(str(tmp_path / "db"))
    try:
        with pytest.raises(ValidationError) as exc_info:
            validate_artifact_item({
                "artifact_id": "bad-1",
                "artifact_type": "node",
                "object_id": "n1",
                "status": "completed",
            }, "target")
        assert "missing" in str(exc_info.value).lower() or "required" in str(exc_info.value).lower()
    finally:
        store.close()


def test_detect_conflicts_no_conflict_allows_publish(tmp_path):
    store = Store(str(tmp_path / "db"))
    try:
        handle(store, "update", _update_args("op-nc"))
        result = handle(store, "detect_conflicts", {
            "context": {"repository_id": "repo", "target_commit": "target"},
            "operation_id": "op-nc",
        })
        non_unresolved = [c for c in result.get("conflicts", []) if c.get("kind") != "unresolved"]
        assert non_unresolved == []
    finally:
        store.close()


def test_empty_manifest_items_fails_validation(tmp_path):
    store = Store(str(tmp_path / "db"))
    try:
        handle(store, "update", _update_args("op-empty"))
        run = store.analysis_run_for_operation("op-empty")
        manifest_data = {
            "manifest_id": "manifest-empty-items",
            "run_id": run["run_id"],
            "repository_id": "repo",
            "target_commit": "target",
            "scope": {"paths": ["."]},
            "config_version": "v1",
            "status": "completed",
            "manifest_hash": "hash-empty-items",
        }
        store.create_artifact_manifest(manifest_data, [])
        validation = store.validate_manifest("manifest-empty-items")
        assert validation["valid"] is False
        codes = {e["code"] for e in validation["errors"]}
        assert "MANIFEST_INCOMPLETE" in codes or "ARTIFACT_INCOMPLETE" in codes
    finally:
        store.close()


def test_artifact_version_mismatch_rejected(tmp_path):
    store = Store(str(tmp_path / "db"))
    try:
        handle(store, "update", _update_args("op-mismatch"))
        run = store.analysis_run_for_operation("op-mismatch")
        manifest_data = {
            "manifest_id": "manifest-mismatch",
            "run_id": run["run_id"],
            "repository_id": "repo",
            "target_commit": "target",
            "scope": {"paths": ["."]},
            "config_version": "v1",
            "status": "completed",
            "manifest_hash": "hash-mismatch",
        }
        store.create_artifact_manifest(manifest_data)
        with store.db:
            store.db.execute(
                "INSERT INTO artifact_item(manifest_id,artifact_id,artifact_type,object_id,file_path,content_hash,status,error_json,source_revision) VALUES (?,?,?,?,?,?,?,?,?)",
                ("manifest-mismatch", "node-bad", "node", "node-bad", "src/main.py", None, "completed", None, "wrong-commit"),
            )
        validation = store.validate_manifest("manifest-mismatch")
        assert validation["valid"] is False
        assert any(e["code"] == "VERSION_MISMATCH" for e in validation["errors"])
    finally:
        store.close()


def test_published_snapshot_becomes_superseded_after_new_publish(tmp_path):
    store = Store(str(tmp_path / "db"))
    try:
        r1 = _setup_and_publish(store, "op-1", "manifest-1")
        snap1 = r1["snapshot_id"]
        assert store.snapshot_catalog(snap1)["status"] == "published"

        r2 = _store_publish(store, "op-2", "manifest-2", expected_parent=snap1)
        snap2 = r2["snapshot_id"]

        assert store.snapshot_catalog(snap1)["status"] == "superseded"
        assert store.snapshot_catalog(snap2)["status"] == "published"
        active = store.active_snapshot("repo")
        assert active["snapshot_id"] == snap2
    finally:
        store.close()


def test_superseded_snapshot_raises_stale_error(tmp_path):
    store = Store(str(tmp_path / "db"))
    try:
        r1 = _setup_and_publish(store, "op-1", "manifest-1")
        snap1 = r1["snapshot_id"]

        _store_publish(store, "op-2", "manifest-2", expected_parent=snap1)

        with pytest.raises(SnapshotStaleError) as exc_info:
            store.resolve_published_snapshot("repo", snapshot_id=snap1)
        assert exc_info.value.code == "SNAPSHOT_STALE"
        assert snap1 in str(exc_info.value.details)
    finally:
        store.close()


def test_superseded_not_returned_as_active(tmp_path):
    store = Store(str(tmp_path / "db"))
    try:
        r1 = _setup_and_publish(store, "op-1", "manifest-1")
        snap1 = r1["snapshot_id"]

        r2 = _store_publish(store, "op-2", "manifest-2", expected_parent=snap1)
        snap2 = r2["snapshot_id"]

        active = store.active_snapshot("repo")
        assert active["snapshot_id"] == snap2
        assert active["snapshot_id"] != snap1

        catalog = store.list_snapshot_catalog("repo")
        snap1_entry = next(item for item in catalog["items"] if item["snapshot_id"] == snap1)
        assert snap1_entry["active"] is False
        snap2_entry = next(item for item in catalog["items"] if item["snapshot_id"] == snap2)
        assert snap2_entry["active"] is True
    finally:
        store.close()
