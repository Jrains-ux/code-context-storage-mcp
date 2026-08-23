from code_context_storage_mcp.execution_context import build_execution_context, query_response


def test_query_metadata_uses_shared_boolean_and_reason_arrays():
    execution = build_execution_context(repository_id="repo", source_revision="commit", snapshot_id="snapshot")
    result = query_response({"items": []}, execution, truncated=True, truncation_reasons=["node_budget_exceeded"], degraded=True, degradation_reasons=["evidence_partial"])
    assert result["truncated"] is True
    assert result["truncation_reasons"] == ["node_budget_exceeded"]
    assert result["degraded"] is True
    assert result["degradation_reasons"] == ["evidence_partial"]
