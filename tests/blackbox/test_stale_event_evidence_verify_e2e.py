from tests.fixtures.sync_publish_fixture import StdioMcpClient


def test_stale_event_and_evidence_verify_are_public(tmp_path):
    with StdioMcpClient(tmp_path / "stale.db") as c:
        target = "git:stale-target"
        updated = c.call("update", {"context": {"repository_id": "stale-public", "target_commit": target},
            "operation_id": "stale-op", "baseline_commit": "git:base", "target_commit": target,
            "scope": {"paths": ["src"]}, "config_version": "v1",
            "changes": [{"status": "M", "path": "src/App.java"}]})
        events = c.call("stale_event", {"context": {"repository_id": "stale-public", "target_commit": target}, "operation_id": "stale-op"})
        assert events["total"] >= 1
        verified = c.call("evidence_verify", {"context": {"repository_id": "stale-public", "target_commit": target}, "evidence_ids": ["missing"]})
        assert verified["valid"] is False
        assert verified["error"]["code"] == "EVIDENCE_REQUIRED"
