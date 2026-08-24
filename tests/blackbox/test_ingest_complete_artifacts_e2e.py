from tests.fixtures.sync_publish_fixture import StdioMcpClient


def test_ingest_publishes_complete_code_artifact_set(tmp_path):
    with StdioMcpClient(tmp_path / "complete.db") as client:
        result = client.call("ingest", {
            "context": {"repository_id": "artifact-fixture"},
            "operation_id": "complete-artifacts", "repository_path": str(tmp_path),
            "scope": {"paths": ["."]}, "config_version": "index-config-v1",
            "artifacts": {
                "evidence": [{"evidence_id": "ev-complete", "repository_id": "artifact-fixture",
                    "evidence_type": "source_range", "file_path": "src/App.java", "extractor": "fixture"}],
                "nodes": [{"node_id": "node-complete", "repository_id": "artifact-fixture", "kind": "Behavior",
                    "sub_kind": "method", "name": "run", "qualified_name": "App#run", "file_path": "src/App.java",
                    "start_line": 1, "end_line": 2, "language": "java", "payload": {},
                    "evidence_refs": ["ev-complete"]}],
                "edges": [{"edge_id": "edge-complete", "repository_id": "artifact-fixture", "from_node_id": "node-complete",
                    "to_node_id": "node-complete", "edge_type": "calls", "evidence_refs": ["ev-complete"]}],
                "node_semantics": [{"semantic_id": "semantic-complete", "node_id": "node-complete",
                    "repository_id": "artifact-fixture", "summary": "runs", "business_terms": [],
                    "semantic_source": "fixture", "evidence_refs": ["ev-complete"], "status": "candidate"}]
            }
        })
        assert result["status"] == "staging"
        assert result["snapshot_id"]
        published = client.call("publish", {"context": {"repository_id": "artifact-fixture", "target_commit": result["target_commit"]},
            "operation_id": "complete-artifacts", "run_id": result["run_id"], "manifest_id": result["manifest_id"],
            "expected_parent_snapshot_id": None})
        assert published["status"] == "published"
