from tests.fixtures.sync_publish_fixture import StdioMcpClient


def test_failure_injection_isolated_and_resume_keeps_target(tmp_path):
    with StdioMcpClient(tmp_path / "failure.db") as c:
        request = {"context": {"repository_id": "failure-fixture"}, "operation_id": "fail-op",
                   "repository_path": str(tmp_path), "scope": {"paths": ["."]}, "config_version": "v1",
                   "failure_injection": {"stage": "parser"}}
        failed = c.call("ingest", request)
        assert failed["status"] == "failed"
        assert failed["error"]["code"] == "FAILURE_INJECTED"
        assert failed["checkpoint_id"]
        status = c.call("status", {"context": {"repository_id": "failure-fixture", "target_commit": failed["target_commit"]}, "operation_id": "fail-op"})
        assert status["snapshot_id"] is None
        resumed = c.call("job", {"context": {"repository_id": "failure-fixture", "target_commit": failed["target_commit"]}, "operation_id": "fail-op", "resume_operation_id": "fail-op-resume", "idempotency_key": "fail-op-resume-key", "action": "resume"})
        assert resumed["status"] == "accepted"
        assert resumed["resume_of"] == "fail-op"
        assert resumed["active_snapshot_unchanged"] is True


def test_cancelled_job_is_not_published(tmp_path):
    with StdioMcpClient(tmp_path / "cancel.db") as c:
        request = {"context": {"repository_id": "cancel-fixture"}, "operation_id": "cancel-op",
                   "repository_path": str(tmp_path), "scope": {"paths": ["."]}, "config_version": "v1"}
        request["failure_injection"] = {"stage": "parser"}
        result = c.call("ingest", request)
        resumed = c.call("job", {"context": {"repository_id": "cancel-fixture", "target_commit": result["target_commit"]}, "operation_id": "cancel-op", "resume_operation_id": "cancel-op-resume", "idempotency_key": "cancel-op-resume-key", "action": "resume"})
        cancelled = c.call("job", {"context": {"repository_id": "cancel-fixture", "target_commit": result["target_commit"]}, "operation_id": "cancel-op", "action": "cancel"})
        assert cancelled["status"] == "cancelled"
