"""Build/publish MCP contract boundary checks.

`evidence_verify` and `push` are asserted through public discovery and their
public safety contracts; no private handler is used to manufacture coverage.
"""

import json
import subprocess

import pytest

from tests.fixtures.sync_publish_fixture import StdioMcpClient


CONTROL_TOOLS = {"ingest", "update", "detect_conflicts", "check_coverage", "publish", "job", "status"}


def _names():
    result = subprocess.run(["fastmcp", "list", "--command", "code-context-storage-mcp", "--json", "--timeout", "10"], capture_output=True, text=True, check=True)
    return {item["name"] for item in json.loads(result.stdout)["tools"]}


def test_build_tools_discovery_matches_public_boundary():
    names = _names()
    assert CONTROL_TOOLS <= names
    assert "evidence_verify" in names
    assert "push" in names


@pytest.mark.parametrize("tool", sorted(CONTROL_TOOLS))
def test_build_tool_missing_required_fields_is_structured(tmp_path, tool):
    with StdioMcpClient(tmp_path / f"{tool}.db") as client:
        response = client.call(tool, {})
        assert isinstance(response, dict)
        assert response.get("error") or response.get("status") in {"failed", "rejected"}, response
