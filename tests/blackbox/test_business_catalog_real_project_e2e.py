from tests.fixtures.sync_publish_fixture import StdioMcpClient


REAL_PROJECT = r"E:\Download\spring-boot-demo-master\spring-boot-demo-29-1"


def test_real_project_parser_candidates_are_business_traceable_but_unconfirmed(tmp_path):
    with StdioMcpClient(tmp_path / "real-business.db") as client:
        ingested = client.call("ingest", {
            "context": {"repository_id": "spring-boot-demo-29-1"},
            "operation_id": "real-business",
            "repository_path": REAL_PROJECT,
            "scope": {"paths": ["."]},
            "config_version": "business-v1",
        })
        published = client.call("publish", {
            "context": {"repository_id": ingested["repository_id"], "target_commit": ingested["target_commit"]},
            "operation_id": ingested["operation_id"], "run_id": ingested["run_id"],
            "manifest_id": ingested["manifest_id"], "expected_parent_snapshot_id": None,
        })
        context = {"repository_id": ingested["repository_id"], "target_commit": ingested["target_commit"], "snapshot_id": published["snapshot_id"]}
        scopes = client.call("list_scopes", context)
        assert scopes["scopes"]
        assert all(item["status"] == "candidate" for item in scopes["scopes"])
        contexts = client.call("list_contexts", context)
        assert contexts["contexts"]
        mappings = client.call("business_mapping_search", {**context, "include_candidates": True})
        assert mappings["mappings"]
        assert all(item["status"] == "candidate" for item in mappings["mappings"])
        search = client.call("business_mapping_search", {**context, "query": "behavior", "include_candidates": True})
        assert search["total"] >= 1
        # Candidate projections are intentionally excluded from the trusted path.
        assert client.call("search_paths", {**context, "context_id": contexts["contexts"][0]["context_id"]})["mappings"] == []
