import json
import os
from pathlib import Path
import subprocess

import pytest


COMMAND_ENV = "KNOWLEDGE_GENERATE_MCP_COMMAND"
TOOLS = {
    "business_directory_get": ["repository_id", "target_commit"],
    "business_context_list": ["repository_id", "target_commit"],
    "business_mapping_list": ["repository_id", "target_commit", "context_id"],
    "semantic_term_search": ["repository_id", "target_commit", "terms"],
    "node_batch_get": ["repository_id", "target_commit", "node_ids"],
    "graph_context_get": ["repository_id", "target_commit", "start_node_ids"],
    "evidence_batch_get": ["repository_id", "target_commit", "evidence_ids"],
}


def test_real_storage_mcp_tools_list_contract():
    raw = os.environ.get(COMMAND_ENV)
    if not raw:
        pytest.skip(f"blocker: {COMMAND_ENV} is not configured")
    command = json.loads(raw)
    messages = [
        {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2025-03-26", "capabilities": {}, "clientInfo": {"name": "contract-test", "version": "1"}}},
        {"jsonrpc": "2.0", "method": "notifications/initialized", "params": {}},
        {"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}},
    ]
    process = subprocess.Popen(command, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    for message in messages:
        process.stdin.write(json.dumps(message) + "\n")
        process.stdin.flush()
    responses=[]
    while len(responses) < 2:
        line=process.stdout.readline()
        if not line: break
        if line.strip(): responses.append(json.loads(line))
    process.terminate(); process.wait(timeout=60)
    assert any(item.get("id") == 1 and "result" in item for item in responses)
    response = next(item for item in responses if item.get("id") == 2)
    definitions = {item["name"]: item for item in response["result"]["tools"]}
    for name, required in TOOLS.items():
        assert name in definitions
        assert definitions[name]["inputSchema"]["required"] == required
