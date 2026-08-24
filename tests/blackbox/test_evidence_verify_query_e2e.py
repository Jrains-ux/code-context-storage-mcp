def test_query_returns_evidence_verification_and_snapshot_context(client):
    result = client.call("query", {"operation_id": "evidence-query", "repository_id": client.repository_id,
        "target_commit": client.target_commit, "source_revision": client.target_commit,
        "snapshot_id": client.snapshot_id, "query": "timeout", "options": {"include_evidence": True}})
    assert result.get("execution_context", {}).get("snapshot_id") == client.snapshot_id
    assert "evidence_verification" in result


def test_query_rejects_non_published_snapshot(client):
    result = client.call("query", {"operation_id": "staging-query", "repository_id": client.repository_id,
        "target_commit": client.target_commit, "source_revision": client.target_commit,
        "snapshot_id": "snapshot-staging-does-not-exist", "query": "timeout"})
    assert result.get("error", {}).get("code") in {"SNAPSHOT_NOT_PUBLISHED", "SNAPSHOT_NOT_FOUND"}, result
