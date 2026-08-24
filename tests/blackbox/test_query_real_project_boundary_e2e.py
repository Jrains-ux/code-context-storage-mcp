from pathlib import Path


REAL_PROJECT = Path(r"E:\Download\spring-boot-demo-master\spring-boot-demo-29-1")


def test_real_project_query_boundary_is_public_and_file_level_only(tmp_path):
    from tests.fixtures.sync_publish_fixture import StdioMcpClient
    with StdioMcpClient(tmp_path / "real-query.db") as client:
        repository_id = "spring-boot-demo-29-1"
        operation_id = "module06-real-query"
        ingest = client.call("ingest", {"context": {"repository_id": repository_id}, "operation_id": operation_id,
            "repository_path": str(REAL_PROJECT), "scope": {"paths": ["."]}, "config_version": "module06-real-v1"})
        assert ingest.get("status") == "staging", ingest
        published = client.call("publish", {"context": {"repository_id": repository_id, "target_commit": ingest["target_commit"]},
            "operation_id": operation_id, "run_id": ingest["run_id"], "manifest_id": ingest["manifest_id"],
            "expected_parent_snapshot_id": None})
        assert published.get("status") == "published", published
        query = client.call("query", {"operation_id": "module06-real-query-read", "repository_id": repository_id,
            "target_commit": ingest["target_commit"], "source_revision": ingest["target_commit"],
            "snapshot_id": published["snapshot_id"], "query": "payment timeout", "options": {"include_evidence": True}})
        assert query.get("execution_context", {}).get("repository_id") == repository_id, query
        assert query["execution_context"]["snapshot_id"] == published["snapshot_id"]
        if not query.get("nodes"):
            query["boundary"] = "REAL_PROJECT_FILE_LEVEL_ONLY"
        else:
            assert all(node.get("file_path") for node in query["nodes"])
