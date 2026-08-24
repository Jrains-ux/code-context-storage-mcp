from tests.fixtures.sync_publish_fixture import StdioMcpClient


def test_sync_runner_uses_update_and_preserves_public_event_boundary(tmp_path):
    with StdioMcpClient(tmp_path / "runner-sync.db") as client:
        request = {
            "request_id": "req-sync-runner", "operation_id": "op-sync-runner",
            "skill_name": "sync", "trigger_text": "同步代码变更",
            "payload": {
                "repository_id": "repo-orders", "target_commit": "content:target",
                "baseline_commit": "content:base", "changes": [{"path": "src/Order.java", "status": "M"}],
                "scope": {"paths": ["src"]}, "config_version": "cfg-v1",
            }, "schema_version": "skill.v1", "tool_version": "code-context-mcp/2.0",
        }
        result = client.call("skill_trigger", request)
        events = client.call("skill_events", {"job_id": result["job_id"]})["events"]
        requests = [event["tool"] for event in events if event["kind"] == "mcp.request"]
        assert requests == ["update"]
        assert result["execution_context"]["repository_id"] == "repo-orders"
        assert result["execution_context"]["source_revision"] == "content:target"


def test_runner_rejects_confirmation_required_without_actor(tmp_path):
    with StdioMcpClient(tmp_path / "runner-confirm.db") as client:
        request = {
            "request_id": "req-confirm-runner", "operation_id": "op-confirm-runner",
            "skill_name": "sync", "trigger_text": "同步并发布变更",
            "payload": {"repository_id": "repo-orders", "requires_confirmation": True},
            "schema_version": "skill.v1", "tool_version": "code-context-mcp/2.0",
        }
        result = client.call("skill_trigger", request)
        assert result["status"] == "failed"
        assert result["result"]["error"]["code"] == "SKILL_CONFIRMATION_REQUIRED"
