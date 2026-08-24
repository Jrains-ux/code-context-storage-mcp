def test_query_trace_readback_returns_ordered_events(client):
    result = client.call("query", {"operation_id": "trace-readback", "repository_id": client.repository_id,
        "target_commit": client.target_commit, "source_revision": client.target_commit,
        "snapshot_id": client.snapshot_id, "query": "timeout", "options": {"include_trace": True}})
    trace_id = result["execution_context"]["query_trace_id"]
    readback = client.call("query_trace_read", {"query_trace_id": trace_id,
        "repository_id": client.repository_id, "snapshot_id": client.snapshot_id})
    assert readback["query_trace_id"] == trace_id
    assert [event["sequence"] for event in readback["events"]] == list(range(1, readback["total"] + 1))
    assert all(event["operation_id"] == "trace-readback" for event in readback["events"])


def test_query_trace_context_mismatch_is_rejected(client):
    result = client.call("query", {"operation_id": "trace-mismatch", "repository_id": client.repository_id,
        "target_commit": client.target_commit, "source_revision": client.target_commit,
        "snapshot_id": client.snapshot_id, "query": "timeout"})
    trace_id = result["execution_context"]["query_trace_id"]
    error = client.call("query_trace_read", {"query_trace_id": trace_id, "repository_id": "other-repository"})
    assert error.get("error", {}).get("code") == "TRACE_CONTEXT_MISMATCH", error
