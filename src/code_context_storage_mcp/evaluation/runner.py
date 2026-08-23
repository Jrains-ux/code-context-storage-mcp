from dataclasses import asdict
from pathlib import Path
from typing import Protocol
import json, time, uuid
from .contracts import EvaluationRequest, EvaluationRunResult, validate_request
from .metrics import calculate_metrics, evaluate_thresholds

class McpClientProtocol(Protocol):
    def call(self, tool_name: str, arguments: dict) -> dict: ...

def run_evaluation(store, request: EvaluationRequest, client: McpClientProtocol, thresholds: dict, report_uri=None) -> EvaluationRunResult:
    validate_request(request)
    run_id=request.evaluation_run_id or "evaluation-" + uuid.uuid4().hex
    results=[]
    for sample in request.samples:
        started=time.perf_counter()
        item={"sample_id":sample["sample_id"],"expected_node_ids":sample["expected_node_ids"],"actual_node_ids":[],"target_commit":request.target_commit,"status":"failed","token_cost":sample.get("token_cost",0)}
        try:
            args={"repository_id":request.repository_id,"target_commit":request.target_commit,"snapshot_id":request.snapshot_id,"query":sample["query"]}
            response=client.call(sample.get("tool_name","semantic_term_search"), args | sample.get("arguments", {}))
            if not isinstance(response, dict): raise ValueError("tool response must be an object")
            item["actual_node_ids"]=response.get("actual_node_ids", response.get("node_ids", [x.get("node_id") for x in response.get("nodes",[]) if isinstance(x,dict)]))
            item["target_commit"]=response.get("target_commit", request.target_commit)
            item["status"]="passed"
        except Exception as exc:
            item["failure"]={"code":"TOOL_CALL_FAILED","message":str(exc),"retryable":False}
        item["latency_ms"]=(time.perf_counter()-started)*1000
        results.append(item)
    metrics=calculate_metrics(results,request.target_commit); thresholds_result=evaluate_thresholds(metrics,thresholds)
    status="passed" if thresholds_result["passed"] and all(x["status"]=="passed" for x in results) else "failed"
    store.create_evaluation_run({"evaluation_run_id":run_id,**{k:getattr(request,k) for k in ("repository_id","target_commit","snapshot_id","tool_version","config_version","golden_set_version")},"status":status,"metrics":metrics,"threshold_results":thresholds_result,"report_uri":report_uri})
    for item in results: store.add_evaluation_sample_result(run_id,item)
    return EvaluationRunResult(run_id,status,metrics,[x for x in results if x["status"]!="passed"],thresholds_result,report_uri,"return_to_caller",results)
