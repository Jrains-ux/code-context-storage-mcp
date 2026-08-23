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
    listed = subprocess.run(command, input=json.dumps({"jsonrpc": "2.0", "id": 1, "method": "tools/list", "params": {}}) + "\n", capture_output=True, text=True, timeout=60)
    assert listed.returncode == 0, listed.stderr
    responses = [json.loads(line) for line in listed.stdout.splitlines() if line.strip()]
    response = next(item for item in responses if item.get("id") == 1)
    definitions = {item["name"]: item for item in response["result"]["tools"]}
    for name, required in TOOLS.items():
        assert name in definitions
        assert definitions[name]["inputSchema"]["required"] == required

