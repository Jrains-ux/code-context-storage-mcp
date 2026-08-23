from code_context_storage_mcp.evaluation.metrics import calculate_metrics, evaluate_thresholds

def test_metrics_include_quality_freshness_latency_and_cost():
    result=calculate_metrics([{"expected_node_ids":["n1"],"actual_node_ids":["n1","n2"],"target_commit":"a"*40,"latency_ms":10,"token_cost":4},{"expected_node_ids":["n3"],"actual_node_ids":[],"target_commit":"a"*40,"latency_ms":20,"token_cost":6}],"a"*40)
    assert result["accuracy"] == .5 and result["recall"] == .5 and result["freshness"] == 1.0 and result["latency_ms"]["p95"] == 20 and result["token_cost"] == 10

def test_threshold_failure_is_explicit_and_non_retryable(): assert evaluate_thresholds({"accuracy":.5},{"accuracy":.8}) == {"passed":False,"failed":["accuracy"],"retryable":False}
