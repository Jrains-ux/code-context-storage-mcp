"""Public trace observability checks; absence is an explicit protocol result."""


def test_query_trace_id_is_per_call_but_trace_readback_is_publicly_required(client):
    args = {"operation_id": "trace-read-1", "repository_id": client.repository_id,
            "target_commit": client.target_commit, "source_revision": client.target_commit,
            "snapshot_id": client.snapshot_id, "query": "timeout"}
    first = client.call("query", args)
    second = client.call("query", {**args, "operation_id": "trace-read-2"})
    first_id = first.get("execution_context", {}).get("query_trace_id")
    second_id = second.get("execution_context", {}).get("query_trace_id")
    assert first_id and second_id and first_id != second_id
    assert client.read_trace(first_id)
    assert client.read_trace(second_id)


def test_natural_language_query_entry_is_not_fabricated(client):
    response = client.call("query", {"operation_id": "trace-test-query", "repository_id": client.repository_id,
        "snapshot_id": client.snapshot_id, "source_revision": client.target_commit,
        "target_commit": client.target_commit,
        "query": "订单支付超时后怎么自动关单"})
    assert response.get("status") in {"ok", "disambiguation_required"}, response
    assert response.get("execution_context", {}).get("query_trace_id")
