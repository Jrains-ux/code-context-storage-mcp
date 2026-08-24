"""Public query intent/refinement contract tests."""


def _request(client, **extra):
    return {"operation_id": extra.pop("operation_id", "intent-query"),
            "repository_id": client.repository_id, "target_commit": client.target_commit,
            "source_revision": client.target_commit, "snapshot_id": client.snapshot_id,
            "query": extra.pop("query", "订单支付超时后怎么自动关单"), **extra}


def test_query_contract_baseline(client):
    result = client.call("query", _request(client))
    assert result.get("status") == "ok", result
    context = result["execution_context"]
    assert context["snapshot_id"] == client.snapshot_id
    assert context["repository_id"] == client.repository_id
    assert result["degraded"] is False


def test_query_missing_required_fields_is_structured(client):
    result = client.call("query", {"operation_id": "missing-query", "repository_id": client.repository_id, "query": "x"})
    assert result.get("error", {}).get("code") == "CONTEXT_REQUIRED", result
    assert set(result["error"]["details"]["missing"]) >= {"snapshot_id", "source_revision"}


def test_normalize_nfkcs_and_two_round_terms(client):
    result = client.call("query", _request(client, query="支付　超时", operation_id="nfkc-query"))
    assert result.get("status") == "ok", result
    events = client.read_trace(result["execution_context"]["query_trace_id"])
    refinement = next(event for event in events if event["tool_name"] == "term_refinement")
    assert refinement["output_summary"]["round"] == 2
    assert refinement["output_summary"]["normalized_terms"]


def test_provider_failure_is_explicitly_degraded(client):
    result = client.call("query", _request(client, operation_id="provider-failure", options={"semantic_provider": "timeout"}))
    assert result.get("status") == "ok", result
    assert result["degraded"] is True
    assert "SEMANTIC_PROVIDER_UNAVAILABLE" in result["degradation_reasons"]
    assert result["confidence"] != "accepted"
