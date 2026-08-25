import re

from code_context_storage_mcp.contracts import RESPONSE_STATUS_FIELDS
from code_context_storage_mcp.execution_context import build_execution_context, query_response

CONTRACT_KEYS = {
    "repository_id", "source_revision", "snapshot_id", "config_version",
    "tool_version", "query_trace_id", "degraded", "degradation_reasons",
}


def _execution():
    return build_execution_context(
        repository_id="repo", source_revision="commit-a",
        snapshot_id="snapshot-1", config_version="cfg-1",
    )


def test_query_response_envelope_has_all_contract_fields():
    execution = _execution()
    envelope = execution.as_dict()
    assert set(envelope) == CONTRACT_KEYS
    assert re.fullmatch(r"[0-9a-f]{32}", envelope["query_trace_id"])
    response = query_response({"nodes": []}, execution)
    assert set(response["execution_context"]) == CONTRACT_KEYS
    assert set(RESPONSE_STATUS_FIELDS) <= set(response)
    assert all(field in response for field in ("execution_context", *RESPONSE_STATUS_FIELDS))


def test_truncated_and_degraded_are_independent_fields():
    truncated_only = query_response({}, _execution(), truncated=True)
    assert truncated_only["truncated"] is True
    assert truncated_only["truncation_reasons"] == []
    assert truncated_only["degraded"] is False
    assert truncated_only["degradation_reasons"] == []

    degraded_only = query_response(
        {}, _execution(), degraded=True, degradation_reasons=["SEMANTIC_PROVIDER_UNAVAILABLE"],
    )
    assert degraded_only["degraded"] is True
    assert degraded_only["degradation_reasons"] == ["SEMANTIC_PROVIDER_UNAVAILABLE"]
    assert degraded_only["truncated"] is False
    assert degraded_only["truncation_reasons"] == []

    both = query_response(
        {}, _execution(), truncated=True, truncation_reasons=["node_budget_exceeded"],
        degraded=True, degradation_reasons=["SEMANTIC_PROVIDER_UNAVAILABLE"],
    )
    assert both["truncated"] is True and both["truncation_reasons"] == ["node_budget_exceeded"]
    assert both["degraded"] is True and both["degradation_reasons"] == ["SEMANTIC_PROVIDER_UNAVAILABLE"]
    assert both["execution_context"]["degraded"] is True
    assert both["execution_context"]["degradation_reasons"] == ["SEMANTIC_PROVIDER_UNAVAILABLE"]
