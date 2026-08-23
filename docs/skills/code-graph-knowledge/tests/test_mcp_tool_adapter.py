import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts import run_mcp_tool


COMMIT = "b" * 40


def params():
    return {"repository_id": "repo", "target_commit": COMMIT}


def fake_run(*args, **kwargs):
    class Completed:
        returncode = 0
        stdout = json.dumps({"jsonrpc": "2.0", "id": 1, "result": {"tools": [{"name": "business_directory_get", "inputSchema": {"required": ["repository_id", "target_commit"]}}]}}) + "\n" + json.dumps({"jsonrpc": "2.0", "id": 2, "result": {"structuredContent": {"repository_id": "repo", "target_commit": COMMIT, "scopes": []}}})
        stderr = ""
    return Completed()


def test_rejects_unregistered_and_write_tools():
    assert run_mcp_tool.run("business_mappings_batch_upsert", params())["code"] == "TOOL_NOT_ALLOWED"
    assert run_mcp_tool.run("unknown", params())["code"] == "TOOL_NOT_ALLOWED"


def test_missing_command_and_required_fields():
    assert run_mcp_tool.run("business_directory_get", params(), command=None)["code"] == "MCP_COMMAND_MISSING"
    bad = {"repository_id": "repo", "target_commit": COMMIT}
    assert run_mcp_tool.run("business_mapping_list", bad, command=["server"])["code"] == "MISSING_REQUIRED_FIELD"


def test_passes_single_stdio_exchange_and_structured_result(monkeypatch):
    monkeypatch.setattr(run_mcp_tool.subprocess, "run", fake_run)
    result = run_mcp_tool.run("business_directory_get", params(), command=["server"])
    assert result["ok"] is True
    assert result["scopes"] == []
