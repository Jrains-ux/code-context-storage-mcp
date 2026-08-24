import pytest

from tests.blackbox.query_traceability_harness import QueryTraceHarness


@pytest.fixture
def client(tmp_path):
    repo = "order-service"
    commit = "1111111111111111111111111111111111111111"
    with QueryTraceHarness(tmp_path / "query.db") as harness:
        ingest = harness.call("ingest", {
            "context": {"repository_id": repo}, "operation_id": "module06-query-seed",
            "repository_path": str(tmp_path), "scope": {"paths": ["."]},
            "config_version": "module06-v1", "target_commit": commit,
            "artifacts": {
                "evidence": [{"evidence_id": "ev-query", "repository_id": repo,
                    "evidence_type": "source_range", "file_path": "Fixture.java",
                    "start_line": 1, "end_line": 2, "source_revision": commit,
                    "extractor": "fixture"}],
                "nodes": [{"node_id": "query-node", "repository_id": repo,
                    "target_commit": commit, "kind": "Behavior", "sub_kind": "method",
                    "name": "timeoutClose", "qualified_name": "Fixture#timeoutClose",
                    "file_path": "Fixture.java", "start_line": 1, "end_line": 2,
                    "language": "java", "payload": {}, "evidence_refs": ["ev-query"]}],
                "edges": [], "node_semantics": [{"semantic_id": "sem-query",
                    "node_id": "query-node", "repository_id": repo, "target_commit": commit,
                    "summary": "timeout close", "business_terms": [{"term": "timeout", "normalized_term": "timeout"}],
                    "semantic_source": "static_analysis", "evidence_refs": ["ev-query"], "status": "accepted"}],
            },
        })
        assert ingest.get("status") == "staging", ingest
        published = harness.call("publish", {"context": {"repository_id": repo, "target_commit": commit},
            "operation_id": "module06-query-seed", "run_id": ingest["run_id"],
            "manifest_id": ingest["manifest_id"], "expected_parent_snapshot_id": None})
        assert published.get("status") == "published", published
        harness.snapshot_id = published["snapshot_id"]
        harness.repository_id = repo
        harness.target_commit = commit
        yield harness
