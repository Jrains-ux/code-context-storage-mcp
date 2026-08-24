from concurrent.futures import ThreadPoolExecutor
from tests.fixtures.sync_publish_fixture import StdioMcpClient


def test_publish_wrong_parent_does_not_change_active(tmp_path):
    db = tmp_path / "atomic.db"
    with StdioMcpClient(db) as c:
        result = c.call("ingest", {"context": {"repository_id": "atomic"}, "operation_id": "atomic-op",
            "repository_path": str(tmp_path), "scope": {"paths": ["."]}, "config_version": "v1"})
        failed = c.call("publish", {"context": {"repository_id": "atomic", "target_commit": result["target_commit"]},
            "operation_id": "atomic-op", "run_id": result["run_id"], "manifest_id": result["manifest_id"],
            "expected_parent_snapshot_id": "wrong-parent"})
        assert failed["error"]["code"] in {"CAS_VERSION_MISMATCH", "SYNC_GATE_BLOCKED"}
        status = c.call("status", {"context": {"repository_id": "atomic", "target_commit": result["target_commit"]}, "operation_id": "atomic-op"})
        assert status.get("snapshot_id") is None


def test_publish_replay_is_idempotent(tmp_path):
    with StdioMcpClient(tmp_path / "replay.db") as c:
        result = c.call("ingest", {"context": {"repository_id": "replay"}, "operation_id": "replay-op",
            "repository_path": str(tmp_path), "scope": {"paths": ["."]}, "config_version": "v1"})
        args = {"context": {"repository_id": "replay", "target_commit": result["target_commit"]}, "operation_id": "replay-op",
            "run_id": result["run_id"], "manifest_id": result["manifest_id"], "expected_parent_snapshot_id": None,
            "idempotency_key": "publish-replay"}
        first = c.call("publish", args)
        second = c.call("publish", args)
        assert first["snapshot_id"] == second["snapshot_id"]
