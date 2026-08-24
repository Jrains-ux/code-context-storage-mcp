from pathlib import Path
from tests.fixtures.sync_publish_fixture import StdioMcpClient


REAL_PROJECT = Path(r"E:\Download\spring-boot-demo-master\spring-boot-demo-29-1")


def test_real_project_consistency_boundary_uses_public_mcp_only(tmp_path):
    assert REAL_PROJECT.is_dir()
    with StdioMcpClient(tmp_path / "real-boundary.db") as client:
        ingest = client.call("ingest", {
            "context": {"repository_id": "spring-boot-demo-29-1"},
            "operation_id": "consistency-real-boundary",
            "repository_path": str(REAL_PROJECT), "scope": {"paths": ["."]},
            "config_version": "consistency-real-v1",
        })
        assert ingest.get("status") == "staging", ingest
        coverage = client.call("check_coverage", {
            "context": {"repository_id": ingest["repository_id"], "target_commit": ingest["target_commit"]},
            "operation_id": ingest["operation_id"], "threshold": 1,
        })
        assert coverage.get("passed") is True, coverage
        published = client.call("publish", {
            "context": {"repository_id": ingest["repository_id"], "target_commit": ingest["target_commit"]},
            "operation_id": ingest["operation_id"], "run_id": ingest["run_id"],
            "manifest_id": ingest["manifest_id"], "expected_parent_snapshot_id": None,
        })
        assert published.get("status") == "published", published
        catalog = client.call("snapshot_catalog", {
            "repository_id": ingest["repository_id"], "status": "published", "page_size": 10,
        })
        assert any(item["snapshot_id"] == published["snapshot_id"] and item["active"] for item in catalog["items"])
        assert all(item["source_revision"] == ingest["target_commit"] for item in catalog["items"])
        nodes = client.call("search_nodes", {
            "repository_id": ingest["repository_id"], "target_commit": ingest["target_commit"],
            "snapshot_id": published["snapshot_id"], "terms": ["main"],
        })
        assert nodes.get("execution_context", {}).get("snapshot_id") == published["snapshot_id"], nodes
        if not nodes.get("matches"):
            # The public result is intentionally classified as file-level only;
            # this test never reads the real source to fill the gap.
            assert nodes.get("total", 0) == 0
