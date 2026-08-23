"""Call one allow-listed Storage MCP query tool over stdio."""

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path


TOOLS = {
    "business_directory_get": ("repository_id", "target_commit"),
    "business_context_list": ("repository_id", "target_commit"),
    "business_mapping_list": ("repository_id", "target_commit", "context_id"),
    "semantic_term_search": ("repository_id", "target_commit", "terms"),
    "node_batch_get": ("repository_id", "target_commit", "node_ids"),
    "graph_context_get": ("repository_id", "target_commit", "start_node_ids"),
    "evidence_batch_get": ("repository_id", "target_commit", "evidence_ids"),
}
TRANSIENT_CODES = {"timeout", "temporary", "unavailable", "io_error", "locked", "retryable"}


def error(code, message, retryable=False, details=None):
    return {"ok": False, "code": code, "message": message, "retryable": retryable, "details": details or {}}


def command_from_env():
    raw = os.environ.get("KNOWLEDGE_GENERATE_MCP_COMMAND")
    if not raw:
        return None
    try:
        command = json.loads(raw)
    except json.JSONDecodeError:
        return None
    return command if isinstance(command, list) and all(isinstance(item, str) for item in command) else None


def rpc_lines(tool, params):
    return "\n".join((
        json.dumps({"jsonrpc": "2.0", "id": 1, "method": "tools/list", "params": {}}),
        json.dumps({"jsonrpc": "2.0", "id": 2, "method": "tools/call", "params": {"name": tool, "arguments": params}}),
        "",
    ))


def response_for(lines, request_id):
    for line in reversed(lines.splitlines()):
        try:
            value = json.loads(line)
        except json.JSONDecodeError:
            continue
        if value.get("id") == request_id:
            return value
    return None


def invoke(command, tool, params):
    try:
        completed = subprocess.run(command, input=rpc_lines(tool, params), capture_output=True, text=True, timeout=60)
    except (OSError, subprocess.TimeoutExpired) as exc:
        return error("MCP_IO_ERROR", "temporary MCP process failure", True, {"type": type(exc).__name__})
    if completed.returncode != 0:
        return error("MCP_PROCESS_ERROR", "MCP process exited unsuccessfully", True, {"returncode": completed.returncode})
    listed = response_for(completed.stdout, 1)
    if not listed or "result" not in listed:
        return error("MCP_PROTOCOL_ERROR", "tools/list response missing", False)
    definitions = listed["result"].get("tools", [])
    definition = next((item for item in definitions if item.get("name") == tool), None)
    if definition is None:
        return error("TOOL_CONTRACT_MISSING", f"tool is not registered: {tool}", False)
    required = definition.get("inputSchema", {}).get("required", [])
    if any(field not in params for field in required):
        return error("TOOL_SCHEMA_MISMATCH", "required schema differs from request", False, {"required": required})
    called = response_for(completed.stdout, 2)
    if not called:
        return error("MCP_PROTOCOL_ERROR", "tools/call response missing", False)
    if "error" in called:
        rpc_error = called["error"]
        code = str(rpc_error.get("code", "MCP_ERROR"))
        retryable = code.lower() in TRANSIENT_CODES or bool(rpc_error.get("data", {}).get("retryable"))
        return error(code, rpc_error.get("message", "MCP tool error"), retryable, rpc_error.get("data", {}))
    result = called.get("result", {})
    if isinstance(result, dict) and "structuredContent" in result:
        result = result["structuredContent"]
    if isinstance(result, dict):
        result.setdefault("ok", True)
    return result


def run(tool, params, command=None):
    if tool not in TOOLS:
        return error("TOOL_NOT_ALLOWED", f"tool is not allow-listed: {tool}", False)
    if not isinstance(params, dict):
        return error("INVALID_PARAMS", "params must be an object", False)
    missing = [field for field in TOOLS[tool] if not params.get(field)]
    if missing:
        return error("MISSING_REQUIRED_FIELD", "required parameter missing", False, {"fields": missing})
    commit = params.get("target_commit", "")
    if not isinstance(commit, str) or len(commit) != 40:
        return error("INVALID_TARGET_COMMIT", "target_commit must be a complete 40-character SHA", False)
    command = command or command_from_env()
    if not command:
        return error("MCP_COMMAND_MISSING", "KNOWLEDGE_GENERATE_MCP_COMMAND is not configured", False)
    for attempt in range(1, 6):
        result = invoke(command, tool, params)
        if not result.get("retryable") or attempt == 5:
            if isinstance(result, dict): result.setdefault("attempts", attempt)
            return result
    return error("MCP_IO_ERROR", "MCP retries exhausted", True)


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("--tool", required=True)
    parser.add_argument("--params", required=True)
    parser.add_argument("--output")
    args = parser.parse_args(argv)
    try:
        params = json.loads(Path(args.params).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        result = error("INVALID_PARAMS_FILE", "cannot read params JSON", False)
    else:
        result = run(args.tool, params)
    serialized = json.dumps(result, ensure_ascii=False, indent=2)
    if args.output:
        Path(args.output).write_text(serialized + "\n", encoding="utf-8")
    else:
        print(serialized)
    return 0 if result.get("ok") else 1


if __name__ == "__main__":
    raise SystemExit(main())
