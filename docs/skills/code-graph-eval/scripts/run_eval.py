import argparse
import json
import subprocess
import time
import uuid
from pathlib import Path


def call(process, request_id, tool_name, arguments):
    started = time.time()
    process.stdin.write(json.dumps({"jsonrpc": "2.0", "id": request_id, "method": "tools/call", "params": {"name": tool_name, "arguments": arguments}}) + "\n")
    process.stdin.flush()
    response = json.loads(process.stdout.readline())
    ended = time.time()
    payload = response.get("result", {})
    if payload.get("content"):
        payload = json.loads(payload["content"][0]["text"])
    return payload, started, ended, response.get("error")


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("--golden-set", required=True)
    parser.add_argument("--tool-version", required=True)
    parser.add_argument("--config-version", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--command", required=True, help="JSON array for the MCP stdio command")
    args = parser.parse_args(argv)
    golden = json.loads(Path(args.golden_set).read_text(encoding="utf-8"))
    process = subprocess.Popen(json.loads(args.command), stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
    try:
        process.stdin.write(json.dumps({"jsonrpc": "2.0", "id": "initialize", "method": "initialize", "params": {"protocolVersion": "2025-03-26", "capabilities": {}, "clientInfo": {"name": "code-graph-eval", "version": args.tool_version}}}) + "\n")
        process.stdin.flush(); json.loads(process.stdout.readline())
        process.stdin.write(json.dumps({"jsonrpc": "2.0", "method": "notifications/initialized", "params": {}}) + "\n"); process.stdin.flush()
        cases = []
        for index, source in enumerate(golden["cases"], 1):
            payload, started, ended, error = call(process, index, source["tool_name"], source["arguments"])
            status = "failed" if error or payload.get("error") else "passed"
            if source["operation"] == "confirm" and status == "passed" and not (payload.get("cas") and source["arguments"].get("actor") and source["arguments"].get("evidence_refs")):
                status = "degraded"
            cases.append({"case_id": source["case_id"], "repository_id": source["repository_id"], "target_commit": source["target_commit"], "requested_target_commit": source["target_commit"], "tool_name": source["tool_name"], "operation": source["operation"], "status": status, "started_at": started, "ended_at": ended, "latency_ms": round((ended - started) * 1000, 3), "truncated": payload.get("truncated", False), "truncation_reasons": payload.get("truncation_reasons", []), "evidence_refs": payload.get("evidence_refs", []), "error_code": (error or payload.get("error", {})).get("code") if isinstance(error or payload.get("error"), dict) else None, "actor": source["arguments"].get("actor"), "cas": payload.get("cas")})
    finally:
        process.terminate(); process.wait(timeout=5)
    failed = [{"case_id": case["case_id"], "status": case["status"]} for case in cases if case["status"] == "failed"]
    status = "failed" if failed else ("degraded" if any(case["status"] == "degraded" for case in cases) else "passed")
    result = {"evaluation_id": str(uuid.uuid4()), "config_version": args.config_version, "golden_set_version": golden["golden_set_version"], "baseline_version": golden.get("baseline_version", "none"), "tool_version": args.tool_version, "cases": cases, "metrics": {"evaluated_cases": len(cases)}, "thresholds": golden.get("thresholds", {}), "failed_cases": failed, "report_path": str(Path(args.output).with_suffix(".md")), "status": status, "cost_metrics_complete": False}
    Path(args.output).parent.mkdir(parents=True, exist_ok=True); Path(args.output).write_text(json.dumps(result, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
