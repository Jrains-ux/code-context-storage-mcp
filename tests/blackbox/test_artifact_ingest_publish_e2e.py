from tests.fixtures.sync_publish_fixture import StdioMcpClient


def _request(tmp_path, op="mixed", artifacts=None):
    return {"context": {"repository_id": "artifact-contract"}, "operation_id": op,
            "repository_path": str(tmp_path), "scope": {"paths": ["."]},
            "config_version": "v1", "artifacts": artifacts or {}}


def test_ingest_rejects_mixed_snapshot_artifacts(tmp_path):
    artifacts = {"nodes": [{"node_id": "n-a", "repository_id": "artifact-contract", "snapshot_id": "snap-a"}],
                 "edges": [{"edge_id": "e-b", "repository_id": "artifact-contract", "snapshot_id": "snap-b"}]}
    with StdioMcpClient(tmp_path / "mixed.db") as c:
        result = c.call("ingest", _request(tmp_path, artifacts=artifacts))
        assert result["error"]["code"] == "ARTIFACT_VERSION_MISMATCH"
        assert result["error"].get("retryable") is False


def test_complete_artifact_ingest_reaches_staging(tmp_path):
    with StdioMcpClient(tmp_path / "valid.db") as c:
        result = c.call("ingest", _request(tmp_path, "valid"))
        assert result["status"] == "staging"
        assert result["snapshot_id"]

