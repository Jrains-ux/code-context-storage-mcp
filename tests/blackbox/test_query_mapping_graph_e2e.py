def test_accepted_mapping_precedes_graph_search(client):
    result = client.call("query", {"operation_id": "mapping-first", "repository_id": client.repository_id,
        "target_commit": client.target_commit, "source_revision": client.target_commit,
        "snapshot_id": client.snapshot_id, "query": "timeout", "options": {"include_evidence": True}})
    assert result.get("status") == "ok", result
    assert "business_refs" in result and "nodes" in result and "edges" in result
    events = client.read_trace(result["execution_context"]["query_trace_id"])
    names = [event["tool_name"] for event in events]
    assert names.index("business_mapping_search") < names.index("graph/evidence")


def test_query_budget_is_explicit(client):
    result = client.call("query", {"operation_id": "budget-query", "repository_id": client.repository_id,
        "target_commit": client.target_commit, "source_revision": client.target_commit,
        "snapshot_id": client.snapshot_id, "query": "timeout", "options": {"max_nodes": 1, "max_edges": 1, "max_depth": 1}})
    assert isinstance(result["truncated"], bool)
    assert isinstance(result["truncation_reasons"], list)
    assert isinstance(result["degraded"], bool)
