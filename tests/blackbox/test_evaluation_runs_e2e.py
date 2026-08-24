from tests.fixtures.sync_publish_fixture import StdioMcpClient
from tests.blackbox.test_business_catalog_mapping_e2e import _seed


def test_golden_set_is_versioned_and_evaluation_gate_is_explicit(tmp_path):
    with StdioMcpClient(tmp_path / "evaluation.db") as client:
        context, _ = _seed(client, tmp_path)
        golden = client.call("evaluation_golden_set", {"golden_set_id": "orders", "repository_id": context["repository_id"], "cases": [{"sample_id": "case-1", "query": "timeout", "expected_node_ids": ["node-timeout"], "required_evidence_ids": ["ev-timeout"]}]})
        assert golden["version"] == 1 and golden["immutable"] is True
        run = client.call("evaluation_run", {**context, "golden_set_id": "orders", "golden_set_version": 1, "thresholds": {"mapping_precision": 1.0}})
        assert run["status"] == "failed"
        assert run["release_gate"]["passed"] is False
        assert "mapping_precision" in run["release_gate"]["failures"] or run["case_results"]
