import os
from tests.fixtures.sync_publish_fixture import StdioMcpClient


def test_knowledge_command_requires_explicit_configuration(tmp_path, monkeypatch):
    monkeypatch.delenv("KNOWLEDGE_GENERATE_MCP_COMMAND", raising=False)
    with StdioMcpClient(tmp_path / "command.db") as client:
        result = client.call("knowledge_command_status", {})
        assert result["configured"] is False
        assert result["status"] == "KNOWLEDGE_COMMAND_NOT_CONFIGURED"


def test_knowledge_command_rejects_shell_syntax(tmp_path, monkeypatch):
    monkeypatch.setenv("KNOWLEDGE_GENERATE_MCP_COMMAND", "python helper.py && echo secret")
    with StdioMcpClient(tmp_path / "command-invalid.db") as client:
        result = client.call("knowledge_command_status", {})
        assert result["error"]["code"] == "KNOWLEDGE_COMMAND_INVALID"
