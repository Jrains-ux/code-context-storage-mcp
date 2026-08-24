"""Public-protocol Bootstrap/Publish checks against the real read-only project."""

from pathlib import Path

import pytest

from tests.fixtures.sync_publish_fixture import StdioMcpClient


REAL_REPOSITORY = Path(r"E:\Download\spring-boot-demo-master\spring-boot-demo-29-1")


def _ingest(client, operation_id="real-bootstrap-test"):
    return client.call("ingest", {
        "context": {"repository_id": "spring-boot-demo-29-1"},
        "operation_id": operation_id,
        "repository_path": str(REAL_REPOSITORY),
        "scope": {"paths": ["."]},
        "config_version": "index-config-v1",
    })


def test_real_bootstrap_publish_and_idempotent_replay(tmp_path):
    with StdioMcpClient(tmp_path / "real-bootstrap.db") as client:
        first = _ingest(client)
        assert first["status"] == "staging"
        assert first["base_commit"] is None
        assert first["content_revision"].startswith("content:")
        assert first["file_count"] > 0

        context = {"repository_id": first["repository_id"], "target_commit": first["target_commit"]}
        job = client.call("job", {"context": context, "operation_id": first["operation_id"]})
        assert job["status"] == "completed"
        assert job["job_id"] == first["operation_id"]

        gate = client.call("check_coverage", {"context": context, "operation_id": first["operation_id"], "threshold": 1})
        assert gate["passed"] is True
        assert gate["coverage"]["files"]["ratio"] == 1.0

        published = client.call("publish", {
            "context": context,
            "operation_id": first["operation_id"],
            "run_id": first["run_id"],
            "manifest_id": first["manifest_id"],
            "expected_parent_snapshot_id": None,
        })
        assert published["status"] == "published"
        assert published["snapshot_id"]

        status = client.call("status", {"context": context, "operation_id": first["operation_id"]})
        assert status["status"] == "published"
        assert status["snapshot_id"] == published["snapshot_id"]
        assert status["analysis_run"]["status"] == "completed"

        replay = _ingest(client)
        assert replay["idempotent_replay"] is True
        assert replay["run_id"] == first["run_id"]
        assert replay["manifest_id"] == first["manifest_id"]


def test_real_bootstrap_rejects_missing_repository_without_internal_exception(tmp_path):
    with StdioMcpClient(tmp_path / "invalid-bootstrap.db") as client:
        response = client.call("ingest", {
            "context": {"repository_id": "spring-boot-demo-29-1"},
            "operation_id": "invalid-bootstrap",
            "repository_path": str(tmp_path / "does-not-exist"),
            "scope": {"paths": ["."]},
            "config_version": "index-config-v1",
        })
        assert response["error"]["code"] == "REPOSITORY_NOT_FOUND"
        assert response["error"]["retryable"] is False


def test_real_publish_cas_failure_keeps_active_snapshot(tmp_path):
    with StdioMcpClient(tmp_path / "cas-bootstrap.db") as client:
        first = _ingest(client, "cas-bootstrap")
        context = {"repository_id": first["repository_id"], "target_commit": first["target_commit"]}
        published = client.call("publish", {
            "context": context, "operation_id": first["operation_id"],
            "run_id": first["run_id"], "manifest_id": first["manifest_id"],
            "expected_parent_snapshot_id": None,
        })
        retry = client.call("publish", {
            "context": context, "operation_id": first["operation_id"],
            "run_id": first["run_id"], "manifest_id": first["manifest_id"],
            "expected_parent_snapshot_id": "stale-parent",
        })
        assert retry["error"]["code"] in {"CAS_VERSION_MISMATCH", "PUBLISH_CONFLICT"}
        status = client.call("status", {"context": context, "operation_id": first["operation_id"]})
        assert status["snapshot_id"] == published["snapshot_id"]
