#!/usr/bin/env python3
"""Execute one permitted Business Mining MCP JSON-RPC request."""
import argparse
import json
import os
import subprocess
import sys
from pathlib import Path


CONTRACT_PATH = Path(__file__).resolve().parents[1] / "references" / "mcp-parameter-contract.json"


def read_contract():
    contract = json.loads(CONTRACT_PATH.read_text(encoding="utf-8"))
    if contract.get("schema_version") != "1.0" or not isinstance(contract.get("tools"), dict):
        raise ValueError("invalid MCP parameter contract")
    return contract


def has_value(payload, path):
    value = payload
    for part in path.split("."):
        if not isinstance(value, dict) or part not in value or value[part] is None:
            return False
        value = value[part]
    return True


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--request", required=True, type=Path)
    parser.add_argument("--output", type=Path)
    arguments = parser.parse_args()

    contract = read_contract()
    command = os.environ.get(contract["command_environment"])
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
    if request.get("method") != "tools/call" or tool_name not in contract["tools"]:
        print("ERROR: request is not a supported Business Mining tools/call request", file=sys.stderr)
        return 2
    tool_contract = contract["tools"][tool_name]
    tool_arguments = request["params"].get("arguments")
    if not isinstance(tool_arguments, dict):
        print("ERROR: tool arguments must be an object", file=sys.stderr)
        return 2
    missing = [path for path in tool_contract["required_paths"] if not has_value(tool_arguments, path)]
    if missing:
        print("ERROR: missing required parameters: " + ", ".join(missing), file=sys.stderr)
        return 2

    handshake = {"jsonrpc": "2.0", "id": "initialize", "method": "initialize", "params": {"protocolVersion": "2025-03-26", "capabilities": {}, "clientInfo": {"name": "business-mining", "version": "1"}}}
    initialized = {"jsonrpc": "2.0", "method": "notifications/initialized", "params": {}}
    process = subprocess.Popen(
        command_parts,
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    try:
        process.stdin.write(json.dumps(handshake) + "\n")
        process.stdin.flush()
        json.loads(process.stdout.readline())
        process.stdin.write(json.dumps(initialized) + "\n")
        process.stdin.write(json.dumps(request) + "\n")
        process.stdin.flush()
        response = json.loads(process.stdout.readline())
    except json.JSONDecodeError:
        print("ERROR: MCP bridge returned invalid JSON", file=sys.stderr)
        return 1
    finally:
        process.stdin.close()
        process.terminate()
        process.wait(timeout=5)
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
