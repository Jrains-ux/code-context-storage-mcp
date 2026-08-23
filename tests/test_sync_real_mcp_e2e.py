from tests.fixtures.sync_publish_fixture import StdioMcpClient


def test_real_stdio_mcp_blocks_publish_without_current_run_artifacts(tmp_path):
    context = {"repository_id": "repo", "target_commit": "target"}
    with StdioMcpClient(tmp_path / "sync.db") as client:
        assert client.call("update", {
            "context": context, "operation_id": "sync-1", "baseline_commit": "base",
            "target_commit": "target", "changes": [{"status": "A", "path": "new.py"}],
            "scope": {"paths": ["."]}, "config_version": "v1",
        })["status"] == "accepted"
        gate = client.call("check_coverage", {"context": context, "operation_id": "sync-1", "threshold": 1})
        assert gate["passed"] is False
        assert gate["coverage"]["files"]["expected"] == 1
        error = client.call("publish", {"context": context, "operation_id": "sync-1"})
        assert error["error"]["code"] == "SYNC_GATE_BLOCKED"
