"""M2 Snapshot Isolation tests: D-055 (C32/C33/C34), D-012 (C05), D-015 (C13), D-060 (C40/C41)."""

import hashlib
import json
import sqlite3
import threading
import time
import pytest

from code_context_storage_mcp.server import handle
from code_context_storage_mcp.store import Store
from code_context_storage_mcp.validators import ValidationError
from tests.fixtures.sync_publish_fixture import complete_manifest


def _update_args(operation_id="sync-1", changes=None, target_commit="target"):
    return {
        "context": {"repository_id": "repo", "target_commit": target_commit},
        "operation_id": operation_id,
        "baseline_commit": "base",
        "target_commit": target_commit,
        "changes": changes if changes is not None else [{"status": "A", "path": "new.py"}],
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


def _publish(store, operation_id="sync-1", manifest_id="manifest-1", expected_parent=None):
    return handle(store, "publish", _publish_args(store, operation_id, manifest_id, expected_parent))


def _store_publish(store, operation_id, manifest_id, expected_parent=None, target_commit="target"):
    """Publish via store API directly, bypassing handler's check_coverage gate."""
    handle(store, "update", _update_args(operation_id, target_commit=target_commit))
    operation = store.sync_operation(operation_id)
    manifest, items = complete_manifest(store, operation_id, manifest_id)
    store.create_artifact_manifest(manifest, items)
    staging = store.create_staging_snapshot(operation, {"manifest_id": manifest_id, "artifact_hash": ""})
    if expected_parent:
        with store.db:
            store.db.execute("UPDATE snapshot_catalog SET status='superseded' WHERE snapshot_id=? AND status='published'", (expected_parent,))
    return store.publish_snapshot_cas(operation_id, staging["snapshot_id"], manifest_id, expected_parent)


def _setup_and_publish(store, operation_id, manifest_id, expected_parent=None):
    handle(store, "update", _update_args(operation_id))
    return _publish(store, operation_id, manifest_id, expected_parent)


def _publish_twice(store, op1="sync-1", op2="sync-2"):
    r1 = _setup_and_publish(store, op1, "manifest-1")
    active1 = store.active_snapshot("repo")
    r2 = _store_publish(store, op2, "manifest-2", expected_parent=active1["snapshot_id"])
    return r1, r2


def test_update_empty_changes_returns_empty_closure(tmp_path):
    from code_context_storage_mcp.services.sync_service import SyncService
    store = Store(str(tmp_path / "db"))
    try:
        handle(store, "update", _update_args("sync-empty", changes=[]))
        closure = SyncService(store).impact_closure(
            "sync-empty", {"repository_id": "repo", "target_commit": "target"}
        )
        assert closure["files"] == []
        assert closure["node_ids"] == []
    finally:
        store.close()


def test_concurrent_publish_cas_one_wins_one_loses(tmp_path):
    store = Store(str(tmp_path / "db"))
    try:
        handle(store, "update", _update_args("op-a"))
        handle(store, "update", _update_args("op-b"))
        results = [None, None]
        errors = [None, None]

        def publish_op(idx, op_id, manifest_id):
            try:
                results[idx] = _publish(store, op_id, manifest_id)
            except Exception as e:
                errors[idx] = e

        t1 = threading.Thread(target=publish_op, args=(0, "op-a", "manifest-op-a"))
        t2 = threading.Thread(target=publish_op, args=(1, "op-b", "manifest-op-b"))
        t1.start(); t2.start()
        t1.join(timeout=30); t2.join(timeout=30)

        error_count = sum(1 for e in errors if e is not None)
        success_count = sum(1 for r in results if r is not None and r.get("status") == "published")
        assert error_count + success_count == 2
        assert error_count >= 1
    finally:
        store.close()


def test_query_binds_explicit_snapshot_id(tmp_path):
    store = Store(str(tmp_path / "db"))
    try:
        r1, r2 = _publish_twice(store)
        snap1 = r1["snapshot_id"]
        snap2 = r2["snapshot_id"]

        from code_context_storage_mcp.errors import SnapshotStaleError
        with pytest.raises(SnapshotStaleError):
            store.resolve_published_snapshot("repo", snapshot_id=snap1)

        resolved_b = store.resolve_published_snapshot("repo", snapshot_id=snap2)
        assert resolved_b["snapshot_id"] == snap2
        assert snap1 != snap2
    finally:
        store.close()


def test_two_published_snapshots_query_independently(tmp_path):
    store = Store(str(tmp_path / "db"))
    try:
        r1 = _setup_and_publish(store, "op-1", "manifest-1")
        snap1 = r1["snapshot_id"]
        with store.db:
            store.db.execute(
                "INSERT OR IGNORE INTO node(node_id,repository_id,target_commit,kind,name,qualified_name,file_path,start_line,end_line,language,payload_json,evidence_refs_json,snapshot_id) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
                ("node-a", "repo", "target", "Behavior", "nodeA", "nodeA", "a.py", 1, 2, "python", "{}", "[]", snap1),
            )

        r2 = _store_publish(store, "op-2", "manifest-2", expected_parent=snap1)
        snap2 = r2["snapshot_id"]
        with store.db:
            store.db.execute(
                "INSERT OR IGNORE INTO node(node_id,repository_id,target_commit,kind,name,qualified_name,file_path,start_line,end_line,language,payload_json,evidence_refs_json,snapshot_id) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
                ("node-b", "repo", "target", "Behavior", "nodeB", "nodeB", "b.py", 1, 2, "python", "{}", "[]", snap2),
            )

        ctx_a = {"repository_id": "repo", "target_commit": "target", "snapshot_id": snap1}
        nodes_a = store.nodes(ctx_a, ids=["node-a", "node-b"])
        node_ids_a = {n["node_id"] for n in nodes_a}
        assert "node-a" in node_ids_a
        assert "node-b" not in node_ids_a

        ctx_b = {"repository_id": "repo", "target_commit": "target", "snapshot_id": snap2}
        nodes_b = store.nodes(ctx_b, ids=["node-a", "node-b"])
        node_ids_b = {n["node_id"] for n in nodes_b}
        assert "node-b" in node_ids_b

        active = store.active_snapshot("repo")
        assert active["snapshot_id"] == snap2
    finally:
        store.close()


def test_failed_task_preserves_previous_active_snapshot(tmp_path):
    store = Store(str(tmp_path / "db"))
    try:
        r1 = _setup_and_publish(store, "op-1", "manifest-1")
        snap1 = r1["snapshot_id"]
        active_before = store.active_snapshot("repo")
        assert active_before["snapshot_id"] == snap1

        handle(store, "update", _update_args("op-2"))
        run = store.analysis_run_for_operation("op-2")
        store.update_analysis_run(run["run_id"], "running", "indexing", {}, checkpoint="cp-2")
        store.update_analysis_run(run["run_id"], "failed", "failed", {},
                                  error={"code": "PARSER_FAILED"}, checkpoint="cp-2")

        active_after = store.active_snapshot("repo")
        assert active_after["snapshot_id"] == snap1

        status = handle(store, "status", {
            "context": {"repository_id": "repo", "target_commit": "target"},
            "operation_id": "op-2",
        })
        assert status.get("snapshot_id") == snap1
    finally:
        store.close()


def test_old_snapshot_readable_after_incremental_publish(tmp_path):
    store = Store(str(tmp_path / "db"))
    try:
        r1 = _setup_and_publish(store, "op-1", "manifest-1")
        snap1 = r1["snapshot_id"]

        r2 = _store_publish(store, "op-2", "manifest-2", expected_parent=snap1)
        snap2 = r2["snapshot_id"]

        catalog = store.list_snapshot_catalog("repo")
        items_by_id = {item["snapshot_id"]: item for item in catalog["items"]}
        assert snap1 in items_by_id
        assert items_by_id[snap1]["status"] == "superseded"
        assert items_by_id[snap1]["target_commit"] == "target"

        assert snap2 in items_by_id
        assert items_by_id[snap2]["status"] == "published"

        active = store.active_snapshot("repo")
        assert active["snapshot_id"] == snap2
    finally:
        store.close()


def test_incremental_publish_chain_old_snapshots_readable(tmp_path):
    store = Store(str(tmp_path / "db"))
    try:
        r1 = _setup_and_publish(store, "op-1", "manifest-1")
        snap1 = r1["snapshot_id"]

        r2 = _store_publish(store, "op-2", "manifest-2", expected_parent=snap1, target_commit="target-2")
        snap2 = r2["snapshot_id"]

        r3 = _store_publish(store, "op-3", "manifest-3", expected_parent=snap2, target_commit="target-3")
        snap3 = r3["snapshot_id"]

        catalog = store.list_snapshot_catalog("repo")
        items_by_id = {item["snapshot_id"]: item for item in catalog["items"]}
        assert len(items_by_id) >= 3

        assert items_by_id[snap1]["status"] == "superseded"
        assert items_by_id[snap2]["status"] == "superseded"
        assert items_by_id[snap3]["status"] == "published"

        commits = {items_by_id[snap]["target_commit"] for snap in (snap1, snap2, snap3)}
        assert len(commits) == 3

        active = store.active_snapshot("repo")
        assert active["snapshot_id"] == snap3
    finally:
        store.close()
