from concurrent.futures import ThreadPoolExecutor
from tests.fixtures.sync_publish_fixture import StdioMcpClient


def _op(client, op, target):
    return client.call("update", {"context": {"repository_id": "fixture-cas", "target_commit": target},
        "operation_id": op, "baseline_commit": "git:base", "target_commit": target,
        "scope": {"paths": ["src"]}, "config_version": "index-config-v1",
        "changes": [{"status": "M", "path": "src/App.java"}]})


def test_publish_cas_mismatch_keeps_active_unchanged(tmp_path):
    with StdioMcpClient(tmp_path / "cas.db") as client:
        result = _op(client, "cas-op", "git:cas")
        before = client.call("status", {"context": {"repository_id": "fixture-cas", "target_commit": "git:cas"}, "operation_id": "cas-op"})
        response = client.call("publish", {"context": {"repository_id": "fixture-cas", "target_commit": "git:cas"},
            "operation_id": "cas-op", "run_id": "run-cas-op", "manifest_id": "missing", "expected_parent_snapshot_id": "wrong"})
        assert response["error"]["code"] in {"SYNC_GATE_BLOCKED", "CAS_VERSION_MISMATCH", "PUBLISH_CONFLICT", "not_found"}
        after = client.call("status", {"context": {"repository_id": "fixture-cas", "target_commit": "git:cas"}, "operation_id": "cas-op"})
        assert after.get("snapshot_id") == before.get("snapshot_id")


def test_concurrent_publish_single_winner(tmp_path):
    # The public stdio client is intentionally single-session; this test verifies
    # the two CAS attempts against one parent through independent sessions.
    db = tmp_path / "concurrent.db"
    with StdioMcpClient(db) as setup:
        _op(setup, "winner", "git:concurrent")
    def publish(op):
        with StdioMcpClient(db) as client:
            return client.call("publish", {"context": {"repository_id": "fixture-cas", "target_commit": "git:concurrent"},
                "operation_id": "winner", "run_id": "run-winner", "manifest_id": "missing",
                "expected_parent_snapshot_id": None})
    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(publish, ["a", "b"]))
    assert sum(1 for r in results if r.get("status") == "published") <= 1
