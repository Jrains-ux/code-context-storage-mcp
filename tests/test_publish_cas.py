import pytest

from code_context_storage_mcp.server import handle
from code_context_storage_mcp.store import Store
from code_context_storage_mcp.validators import ValidationError
from tests.fixtures.sync_publish_fixture import complete_manifest


def _update():
    return {"context": {"repository_id": "repo", "target_commit": "target"}, "operation_id": "cas-op", "baseline_commit": "base", "target_commit": "target", "changes": [{"status": "A", "path": "new.py"}], "scope": {"paths": ["."]}, "config_version": "v1"}


def _publish(store, expected_parent=None):
    manifest, items = complete_manifest(store, "cas-op")
    return handle(store, "publish", {"context": {"repository_id": "repo", "target_commit": "target"}, "operation_id": "cas-op", "run_id": "run-cas-op", "manifest_id": "manifest-1", "manifest": manifest, "items": items, "expected_parent_snapshot_id": expected_parent})


def test_publish_cas_failure_does_not_change_active_snapshot(tmp_path):
    store = Store(str(tmp_path / "db"))
    try:
        handle(store, "update", _update())
        first = _publish(store)
        with pytest.raises(ValidationError) as exc:
            _publish(store, "stale-parent")
        assert exc.value.code == "CAS_VERSION_MISMATCH"
        assert store.active_snapshot("repo")["snapshot_id"] == first["snapshot_id"]
        assert store.snapshot_catalog(first["snapshot_id"])["status"] == "published"
    finally:
        store.close()
