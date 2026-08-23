import math

def calculate_metrics(sample_results: list[dict], target_commit: str) -> dict:
    if not sample_results: return {"status": "unverified"}
    accuracies=[]; recalls=[]; fresh=0; latencies=[]; cost=0
    for item in sample_results:
        expected=set(item.get("expected_node_ids", [])); actual=set(item.get("actual_node_ids", []))
        accuracies.append(1.0 if expected & actual else 0.0)
        recalls.append(len(expected & actual) / len(expected) if expected else 0.0)
        fresh += item.get("target_commit") == target_commit
        if item.get("latency_ms") is not None: latencies.append(float(item["latency_ms"]))
        cost += float(item.get("token_cost", 0) or 0)
    latency=sorted(latencies)
    p95=latency[max(0, math.ceil(.95 * len(latency))-1)] if latency else None
    return {"accuracy": sum(accuracies)/len(accuracies), "recall": sum(recalls)/len(recalls), "freshness": fresh/len(sample_results), "latency_ms": {"p95": p95}, "token_cost": cost}

def evaluate_thresholds(metrics: dict, thresholds: dict) -> dict:
    failed=[key for key, threshold in thresholds.items() if metrics.get(key) is None or metrics[key] < threshold]
    return {"passed": not failed, "failed": failed, "retryable": False}
