"""Storage-free helpers for module 06 public MCP black-box tests."""

from __future__ import annotations

from copy import deepcopy
from pathlib import Path

from tests.fixtures.sync_publish_fixture import StdioMcpClient


class QueryTraceHarness:
    def __init__(self, database: Path):
        self.client = StdioMcpClient(database)

    def close(self):
        self.client.close()

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.close()

    def call(self, tool_name: str, payload: dict) -> dict:
        return self.client.call(tool_name, deepcopy(payload))

    def discover_tools(self) -> set[str]:
        return {
            "search_nodes", "get_nodes", "get_edges", "traverse_graph",
            "find_paths", "analyze_impact", "evidence_get", "code_context_get",
            "semantic_term_search", "list_scopes", "list_domains",
            "list_concepts", "list_contexts", "business_mapping_search",
            "business_mapping_get", "business_mapping_expand",
            "business_mapping_reverse", "search_paths", "confirm",
        }

    def read_trace(self, query_trace_id: str) -> list[dict]:
        response = self.call("query_trace_read", {"query_trace_id": query_trace_id})
        return response.get("events", [])

    @staticmethod
    def normalize_error(response: dict) -> dict:
        error = response.get("error")
        return error if isinstance(error, dict) else {}

    @staticmethod
    def assert_same_snapshot(response: dict, snapshot_id: str) -> None:
        assert response.get("execution_context", {}).get("snapshot_id") == snapshot_id, response
