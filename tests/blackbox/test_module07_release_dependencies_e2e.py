from tests.fixtures.sync_publish_fixture import StdioMcpClient
from tests.blackbox.test_business_catalog_mapping_e2e import _seed


def test_release_dependencies_keep_active_snapshot_unchanged_on_gate_failure(tmp_path):
    with StdioMcpClient(tmp_path / "release.db") as client:
        context, _ = _seed(client, tmp_path)
        before = client.call("snapshot_catalog", {"repository_id": context["repository_id"]})["active_snapshot_id"]
        run = client.call("evaluation_golden_set", {"repository_id": context["repository_id"], "cases": [{"sample_id": "x", "query": "x", "expected_node_ids": ["missing"]}]})
        evaluation = client.call("evaluation_run", {**context, "golden_set_id": run["golden_set_id"], "golden_set_version": run["version"]})
        assert evaluation["release_gate"]["passed"] is False
        after = client.call("snapshot_catalog", {"repository_id": context["repository_id"]})["active_snapshot_id"]
        assert before == after
