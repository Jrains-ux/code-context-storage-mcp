from tests.fixtures.sync_publish_fixture import StdioMcpClient

REAL_PROJECT = r"E:\Download\spring-boot-demo-master\spring-boot-demo-29-1"


def test_real_project_public_bootstrap_emits_parser_artifacts(tmp_path):
    with StdioMcpClient(tmp_path / "real-graph.db") as c:
        result = c.call("ingest", {"context": {"repository_id": "spring-boot-demo-29-1"}, "operation_id": "real-graph",
            "repository_path": REAL_PROJECT, "scope": {"paths": ["."]}, "config_version": "parser-v1"})
        assert result["content_revision"].startswith("content:")
        assert result["file_count"] > 0
        gate = c.call("check_coverage", {"context": {"repository_id": result["repository_id"], "target_commit": result["target_commit"]}, "operation_id": "real-graph", "threshold": 1})
        assert gate["coverage"]["nodes"]["expected"] > 0
        assert gate["coverage"]["edges"]["expected"] > 0
        assert gate["coverage"]["semantics"]["expected"] > 0
        assert gate["coverage"]["evidence"]["expected"] > 0
        published = c.call("publish", {"context": {"repository_id": result["repository_id"], "target_commit": result["target_commit"]}, "operation_id": "real-graph", "run_id": result["run_id"], "manifest_id": result["manifest_id"], "expected_parent_snapshot_id": None})
        assert published["status"] == "published", published
        nodes = c.call("search_nodes", {"repository_id": result["repository_id"], "target_commit": result["target_commit"], "terms": ["main"], "limit": 100})
        assert nodes.get("matches"), nodes
        node_id = nodes["matches"][0]["node_id"]
        node = c.call("get_nodes", {"repository_id": result["repository_id"], "target_commit": result["target_commit"], "snapshot_id": published["snapshot_id"], "node_ids": [node_id]})["nodes"][0]
        evidence_id = node["evidence_refs"][0]
        evidence = c.call("evidence_get", {"repository_id": result["repository_id"], "target_commit": result["target_commit"], "snapshot_id": published["snapshot_id"], "evidence_ids": [evidence_id], "include_snippet": True})["evidence"][0]
        verified = c.call("evidence_verify", {"repository_id": result["repository_id"], "target_commit": result["target_commit"], "snapshot_id": published["snapshot_id"], "evidence_id": evidence_id, "file_path": evidence["file_path"], "start_line": evidence["start_line"], "end_line": evidence["end_line"], "source_hash": evidence["source_hash"], "snippet_hash": evidence["snippet_hash"]})
        assert verified["valid"] is True, verified
