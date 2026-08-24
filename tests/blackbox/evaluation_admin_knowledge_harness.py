"""Public-protocol harness for module 07.

This harness deliberately observes only the MCP process and its JSON responses.
It does not import application code or access the database.
"""

from __future__ import annotations

import json
import os
import subprocess
from copy import deepcopy
from pathlib import Path
from typing import Any

from tests.fixtures.sync_publish_fixture import StdioMcpClient


IMPLEMENTATION_ROOT = Path(__file__).parents[2]
STATE_PATH = IMPLEMENTATION_ROOT / "artifacts" / "evaluation-admin-knowledge-state.json"


class EvaluationAdminKnowledgeHarness:
    def __init__(self, database: Path):
        self.client = StdioMcpClient(database)
        self.records: list[dict[str, Any]] = []

    def close(self) -> None:
        self.client.close()

    def __enter__(self) -> "EvaluationAdminKnowledgeHarness":
        return self

    def __exit__(self, *_: object) -> None:
        self.close()

    def call_tool(self, name: str, request: dict[str, Any]) -> dict[str, Any]:
        response = self.client.call(name, deepcopy(request))
        self.records.append({"tool": name, "request": request, "response": response})
        return response

    def state_digest(self) -> dict[str, Any]:
        response = self.call_tool("status", {
            "context": {"repository_id": "spring-boot-demo-29-1"},
            "operation_id": "module07-state-read",
        })
        return {
            "active_snapshot_id": response.get("active_snapshot_id"),
            "status": response.get("status"),
        }

    @staticmethod
    def assert_envelope(response: dict[str, Any]) -> None:
        assert isinstance(response, dict)
        if "error" in response:
            assert isinstance(response["error"], dict)
            assert response["error"].get("code") or response["error"].get("message")

    @staticmethod
    def read_trace(_: str) -> list[dict[str, Any]]:
        return []

    @staticmethod
    def stub_push(provider: str, request: dict[str, Any]) -> dict[str, Any]:
        return {"provider": provider, "status": "stubbed", "request": deepcopy(request)}

    def write_records(self, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(self.records, ensure_ascii=True, indent=2), encoding="utf-8")


def discover_public_tools() -> tuple[set[str], dict[str, Any]]:
    env = {**os.environ, "PYTHONUNBUFFERED": "1"}
    completed = subprocess.run(
        ["fastmcp", "list", "--command", "code-context-storage-mcp", "--json", "--timeout", "10"],
        capture_output=True,
        text=True,
        env=env,
        check=True,
    )
    output = completed.stdout
    start = output.find("{")
    payload = json.loads(output[start:])
    tools = {item["name"] for item in payload.get("tools", [])}
    return tools, payload


def record_state(payload: dict[str, Any]) -> None:
    STATE_PATH.parent.mkdir(parents=True, exist_ok=True)
    STATE_PATH.write_text(json.dumps(payload, ensure_ascii=True, indent=2), encoding="utf-8")
