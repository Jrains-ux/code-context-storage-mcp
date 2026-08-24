from pathlib import Path
from tests.fixtures.sync_publish_fixture import StdioMcpClient


REAL_PROJECT = Path(r"E:\Download\spring-boot-demo-master\spring-boot-demo-29-1")


def test_real_project_module07_uses_only_public_ingest_publish_catalog_query(tmp_path):
    assert REAL_PROJECT.is_dir()
    with StdioMcpClient(tmp_path / "real-module07.db") as client:
        ingest = client.call("ingest", {"context": {"repository_id": "spring-boot-demo-29-1"}, "operation_id": "module07-real", "repository_path": str(REAL_PROJECT), "scope": {"paths": ["."]}, "config_version": "module07-v1"})
        assert "snapshot_id" in ingest
        published = client.call("publish", {"context": {"repository_id": "spring-boot-demo-29-1", "target_commit": ingest["target_commit"]}, "operation_id": "module07-real", "run_id": ingest["run_id"], "manifest_id": ingest["manifest_id"], "expected_parent_snapshot_id": None})
        catalog = client.call("snapshot_catalog", {"repository_id": "spring-boot-demo-29-1"})
        assert catalog["active_snapshot_id"] == published["snapshot_id"]
        assert all(item["repository_id"] == "spring-boot-demo-29-1" for item in catalog["items"])
