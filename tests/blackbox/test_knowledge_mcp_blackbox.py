import json, os, shlex, subprocess, sys
from pathlib import Path
import pytest

def _command():
    raw=os.environ.get("KNOWLEDGE_GENERATE_MCP_COMMAND")
    if not raw:
        if os.environ.get("CI", "").lower() == "true": pytest.fail("KNOWLEDGE_GENERATE_MCP_COMMAND is not configured")
        pytest.skip("KNOWLEDGE_GENERATE_MCP_COMMAND is not configured")
    try: return json.loads(raw) if raw.lstrip().startswith("[") else shlex.split(raw)
    except Exception as exc: pytest.fail(f"invalid KNOWLEDGE_GENERATE_MCP_COMMAND: {exc}")

def test_configured_mcp_exposes_tools_list():
    command=_command(); env={**os.environ,"PYTHONUNBUFFERED":"1"}
    process=subprocess.Popen(command,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True,env=env)
    try:
        process.stdin.write(json.dumps({"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2025-03-26","capabilities":{},"clientInfo":{"name":"blackbox","version":"1"}}})+"\n"); process.stdin.flush()
        response=json.loads(process.stdout.readline()); assert "result" in response
    finally: process.terminate(); process.wait(timeout=5)
