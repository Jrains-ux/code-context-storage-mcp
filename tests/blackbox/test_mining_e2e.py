from tests.fixtures.sync_publish_fixture import StdioMcpClient
from tests.blackbox.test_business_catalog_mapping_e2e import _seed


def test_mining_discover_is_read_only_and_evidence_bound(tmp_path):
    with StdioMcpClient(tmp_path / "mining.db") as client:
        context, mapping = _seed(client, tmp_path)
        result = client.call("mining_discover", {**context, "scope": "order"})
        assert result["status"] == "candidate"
        assert result["read_only"] is True
        assert result["snapshot_id"] == context["snapshot_id"]
        assert result["source_revision"] == context["target_commit"]
        assert all(item["status"] == "candidate" for item in result["candidates"])
        assert all(item["snapshot_id"] == context["snapshot_id"] for item in result["candidates"])


def test_mining_run_replay_and_payload_conflict(tmp_path):
    with StdioMcpClient(tmp_path / "mining-replay.db") as client:
        context, _ = _seed(client, tmp_path)
        request = {**context, "mode": "read_only", "operation_id": "mine-1"}
        first = client.call("mining_run", request)
        second = client.call("mining_run", request)
        assert first["run_id"] == second["run_id"]
        assert second["idempotent_replay"] is True
        conflict = client.call("mining_run", {**request, "scope": "other"})
        assert conflict["error"]["code"] == "OPERATION_PAYLOAD_CONFLICT"


def test_mining_rejects_non_read_only_mode(tmp_path):
    with StdioMcpClient(tmp_path / "mining-mode.db") as client:
        context, _ = _seed(client, tmp_path)
        result = client.call("mining_run", {**context, "mode": "write", "operation_id": "mine-write"})
        assert result["error"]["code"] == "INVALID_ARGUMENT"
