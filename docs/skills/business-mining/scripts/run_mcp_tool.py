#!/usr/bin/env python3
"""Execute one permitted Business Mining MCP JSON-RPC request."""
import argparse
import json
import os
import subprocess
import sys
from pathlib import Path


SUPPORTED_TOOLS = {
    "graph_context_get",
    "node_batch_get",
    "evidence_batch_get",
    "business_candidates_validate",
    "business_directory_batch_upsert",
    "business_contexts_batch_upsert",
    "business_mappings_validate",
    "business_mappings_batch_upsert",
    "business_coverage_record",
}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--request", required=True, type=Path)
    parser.add_argument("--output", type=Path)
    arguments = parser.parse_args()

    command = os.environ.get("BUSINESS_MINING_MCP_COMMAND")
    if not command:
        print("ERROR: BUSINESS_MINING_MCP_COMMAND is required", file=sys.stderr)
        return 2
    try:
        command_parts = json.loads(command)
    except json.JSONDecodeError:
        print("ERROR: BUSINESS_MINING_MCP_COMMAND must be a JSON command array", file=sys.stderr)
        return 2
    if not isinstance(command_parts, list) or not command_parts or not all(isinstance(part, str) and part for part in command_parts):
        print("ERROR: invalid MCP command array", file=sys.stderr)
        return 2

    request = json.loads(arguments.request.read_text(encoding="utf-8-sig"))
    tool_name = request.get("params", {}).get("name")
    if request.get("method") != "tools/call" or tool_name not in SUPPORTED_TOOLS:
        print("ERROR: request is not a supported Business Mining tools/call request", file=sys.stderr)
        return 2

    result = subprocess.run(command_parts, input=json.dumps(request) + "\n", text=True, capture_output=True, encoding="utf-8")
    if result.returncode:
        print(result.stderr, file=sys.stderr)
        return result.returncode
    try:
        response = json.loads(result.stdout)
    except json.JSONDecodeError:
        print("ERROR: MCP bridge returned invalid JSON", file=sys.stderr)
        return 1
    if response.get("error") or response.get("jsonrpc") != "2.0" or "result" not in response:
        print(json.dumps(response.get("error") or {"message": "invalid MCP response"}), file=sys.stderr)
        return 1

    encoded = json.dumps(response["result"], ensure_ascii=False, indent=2) + "\n"
    if arguments.output:
        arguments.output.write_text(encoded, encoding="utf-8")
    else:
        print(encoded, end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
