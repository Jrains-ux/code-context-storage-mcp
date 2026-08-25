from tests.fixtures.sync_publish_fixture import StdioMcpClient


TARGET_REPOSITORY = r"E:\AiDoc\project\code-context-storage-mcp"


def test_g1c_failure_resume_cancel_and_replay_are_publicly_bound(tmp_path):
    with StdioMcpClient(tmp_path / "g1c-recovery.db") as c:
        base = {"context": {"repository_id": "g1c", "target_commit": ""}, "operation_id": "g1c-fail",
                "repository_path": TARGET_REPOSITORY, "scope": {"paths": ["."]}, "config_version": "v1",
                "failure_injection": {"stage": "parser"}}
        del base["context"]["target_commit"]
        failed = c.call("ingest", base)
        assert failed["status"] == "failed"
        assert failed["checkpoint_id"]
        context = {"repository_id": "g1c", "target_commit": failed["target_commit"]}
        args = {"context": context, "operation_id": "g1c-fail", "resume_operation_id": "g1c-fail-resume",
                "idempotency_key": "g1c-resume-key", "action": "resume"}
        first = c.call("job", args)
        replay = c.call("job", args)
        assert first["resume_of"] == "g1c-fail"
        assert first["active_snapshot_unchanged"] is True
        assert {key: value for key, value in replay.items() if key != "request_id"} == {key: value for key, value in first.items() if key != "request_id"}
        cancelled = c.call("job", {"context": context, "operation_id": "g1c-fail", "action": "cancel"})
        assert cancelled["status"] == "cancelled"
        terminal = c.call("job", {"context": context, "operation_id": "g1c-fail", "action": "cancel"})
        assert terminal["error"]["code"] == "JOB_NOT_CANCELLABLE"


def test_g1c_wrong_parent_returns_retryable_cas_and_keeps_active_readable(tmp_path):
    with StdioMcpClient(tmp_path / "g1c-cas.db") as c:
        result = c.call("ingest", {"context": {"repository_id": "g1c-cas"}, "operation_id": "g1c-cas-op",
            "repository_path": TARGET_REPOSITORY, "scope": {"paths": ["."]}, "config_version": "v1"})
        failed = c.call("publish", {"context": {"repository_id": "g1c-cas", "target_commit": result["target_commit"]},
            "operation_id": "g1c-cas-op", "run_id": result["run_id"], "manifest_id": result["manifest_id"],
            "expected_parent_snapshot_id": "wrong-parent"})
        assert failed["error"]["code"] == "CAS_VERSION_MISMATCH"
        assert failed["error"]["retryable"] is True
        assert failed["error"]["details"]["commit_guarantee"] == "none"
        status = c.call("status", {"context": {"repository_id": "g1c-cas", "target_commit": result["target_commit"]},
            "operation_id": "g1c-cas-op"})
        assert status["snapshot_id"] is None
