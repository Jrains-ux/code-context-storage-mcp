def test_provider_failure_is_explicitly_degraded(client):
    result = client.call("query", {"operation_id": "provider-timeout", "repository_id": client.repository_id,
        "target_commit": client.target_commit, "source_revision": client.target_commit,
        "snapshot_id": client.snapshot_id, "query": "timeout", "options": {"semantic_provider": "timeout"}})
    assert result["degraded"] is True
    assert "SEMANTIC_PROVIDER_UNAVAILABLE" in result["degradation_reasons"]
    assert result["confidence"] != "accepted"


def test_published_empty_result_is_structured(client):
    result = client.call("query", {"operation_id": "empty-query", "repository_id": client.repository_id,
        "target_commit": client.target_commit, "source_revision": client.target_commit,
        "snapshot_id": client.snapshot_id, "query": "term-that-does-not-exist"})
    assert result["status"] == "ok"
    assert result["nodes"] == []
    assert result["edges"] == []
    assert result["total"] == 0
    assert result["degraded"] is False


def test_query_trace_request_hash_and_order_are_stable(client):
    result = client.call("query", {"operation_id": "trace-order", "repository_id": client.repository_id,
        "target_commit": client.target_commit, "source_revision": client.target_commit,
        "snapshot_id": client.snapshot_id, "query": "timeout"})
    events = client.read_trace(result["execution_context"]["query_trace_id"])
    assert [event["sequence"] for event in events] == list(range(1, len(events) + 1))
    assert all(event["request_hash"] for event in events)
