import pytest

from code_context_storage_mcp.store import Store
from code_context_storage_mcp.validators import ValidationError


def _operation(store, operation_id="op-1", repository_id="repo-1", target_commit="commit-1"):
    return store.create_sync_operation({
        "operation_id": operation_id,
        "repository_id": repository_id,
        "baseline_commit": "commit-0",
        "target_commit": target_commit,
        "scope": {"paths": ["."]},
        "config_version": "cfg-1",
        "changes": [],
    })


def test_snapshot_control_plane_tables_exist(tmp_path):
    store = Store(str(tmp_path / "schema.db"))
    try:
        tables = {
            row[0]
            for row in store.db.execute(
                "SELECT name FROM sqlite_master WHERE type='table'"
            )
        }
        assert {"snapshot_catalog", "artifact_manifest", "repository_active_snapshot"} <= tables
        assert "snapshot_id" in {
            row[1] for row in store.db.execute("PRAGMA table_info(node)")
        }
    finally:
        store.close()


def test_resolvers_require_published_snapshot_and_bind_context(tmp_path):
    store = Store(str(tmp_path / "resolver.db"))
    try:
        operation = _operation(store)
        store.create_analysis_run(operation["operation_id"], {
            "run_id": "run-op-1", "repository_id": "repo-1", "baseline_commit": "commit-0",
            "target_commit": "commit-1", "scope": {"paths": ["."]}, "config_version": "cfg-1",
        })
        store.create_artifact_manifest({
            "manifest_id": "manifest-1", "run_id": "run-op-1", "repository_id": "repo-1",
            "target_commit": "commit-1", "scope": {"paths": ["."]}, "config_version": "cfg-1",
            "status": "staging", "manifest_hash": "hash-1",
        })
        snapshot = store.create_staging_snapshot(operation, {
            "manifest_id": "manifest-1", "artifact_hash": "hash-1"
        })
        with pytest.raises(ValidationError) as exc:
            store.resolve_read_snapshot("repo-1", snapshot["snapshot_id"])
        assert exc.value.code == "SNAPSHOT_NOT_PUBLISHED"
        with pytest.raises(ValidationError) as exc:
            store.resolve_read_snapshot("repo-1", "missing")
        assert exc.value.code == "SNAPSHOT_NOT_FOUND"
        assert store.resolve_write_snapshot(operation["operation_id"])["snapshot_id"] == snapshot["snapshot_id"]
    finally:
        store.close()


def test_publish_snapshot_cas_uses_manifest_and_expected_parent(tmp_path):
    store = Store(str(tmp_path / "publish.db"))
    try:
        operation = _operation(store)
        store.create_analysis_run(operation["operation_id"], {
            "run_id": "run-op-1", "repository_id": "repo-1", "baseline_commit": "commit-0",
            "target_commit": "commit-1", "scope": {"paths": ["."]}, "config_version": "cfg-1",
        })
        store.create_artifact_manifest({
            "manifest_id": "manifest-1", "run_id": "run-op-1", "repository_id": "repo-1",
            "target_commit": "commit-1", "scope": {"paths": ["."]}, "config_version": "cfg-1",
            "status": "staging", "manifest_hash": "hash-1",
        })
        snapshot = store.create_staging_snapshot(operation, {
            "manifest_id": "manifest-1", "artifact_hash": "hash-1"
        })
        with pytest.raises(ValidationError) as exc:
            store.publish_snapshot_cas(
                operation["operation_id"], snapshot["snapshot_id"],
                "manifest-1", None,
            )
        assert exc.value.code == "MANIFEST_INVALID"
    finally:
        store.close()
