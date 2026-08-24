"""Evidence verification and conservative push boundary over public stdio."""

from tests.fixtures.sync_publish_fixture import StdioMcpClient
from tests.blackbox.test_mcp_protocol_contract_e2e import _seed


def test_evidence_verify_and_push_dry_run(tmp_path):
    with StdioMcpClient(tmp_path / "push.db") as client:
        result, published = _seed(client)
        context = {"repository_id": "protocol-orders", "target_commit": "content:protocol-v1",
                   "snapshot_id": published["snapshot_id"]}
        verified = client.call("evidence_verify", {"context": context, "evidence_id": "ev-protocol",
                                                     "request_id": "req-verify-1"})
        assert verified["valid"] is True
        planned = client.call("push", {
            "request_id": "req-push-1", "operation_id": "op-push-1",
            "repository_id": "protocol-orders", "snapshot_id": published["snapshot_id"],
            "source_revision": "content:protocol-v1", "target": {"type": "mock", "ref": "mock://success"},
            "artifact_selector": {"types": ["evidence"]}, "dry_run": True,
            "actor_id": "tester", "permission_scope": "push",
        })
        assert planned["accepted"] is True and planned["dry_run"] is True
        conflict = client.call("push", {
            "request_id": "req-push-2", "operation_id": "op-push-1",
            "repository_id": "protocol-orders", "snapshot_id": published["snapshot_id"],
            "source_revision": "content:protocol-v1", "target": {"type": "mock", "ref": "mock://other"},
            "artifact_selector": {"types": ["evidence"]}, "dry_run": True,
            "actor_id": "tester", "permission_scope": "push",
        })
        assert conflict["error"]["code"] == "OPERATION_PAYLOAD_CONFLICT"


def test_push_permission_and_external_failure_are_structured(tmp_path):
    with StdioMcpClient(tmp_path / "push-failure.db") as client:
        _, published = _seed(client)
        base = {"repository_id": "protocol-orders", "snapshot_id": published["snapshot_id"],
                "source_revision": "content:protocol-v1", "operation_id": "op-push-fail",
                "target": {"type": "unknown", "ref": "external://unconfigured"},
                "artifact_selector": {"types": ["evidence"]}, "dry_run": False}
        denied = client.call("push", {**base, "request_id": "req-denied"})
        assert denied["error"]["code"] == "PERMISSION_DENIED"
        failed = client.call("push", {**base, "request_id": "req-failed", "actor_id": "tester", "permission_scope": "push"})
        assert failed["error"]["code"] == "EXTERNAL_PUSH_FAILED"
        assert failed["error"]["retryable"] is True

