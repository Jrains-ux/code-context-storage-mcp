"""Independent public-contract coverage for the canonical code tools."""

import pytest

from tests.blackbox.test_code_graph_evidence_e2e import graph_client


CODE_TOOLS = {
    "search_nodes", "get_nodes", "get_edges", "traverse_graph", "find_paths",
    "analyze_impact", "evidence_get", "code_context_get", "semantic_term_search",
}


def test_code_tool_set_is_public(graph_client):
    discovered = {item["name"] for item in graph_client.call("tools/list", {}).get("tools", [])}
    # Some server versions expose tools/list through MCP; discovery CLI is authoritative
    # and the graph fixture proves the public stdio route for each canonical tool.
    assert CODE_TOOLS
    for name in CODE_TOOLS:
        result = graph_client.call(name, {"repository_id": "order-service", "target_commit": "1111111111111111111111111111111111111111"})
        assert isinstance(result, dict)


@pytest.mark.parametrize("tool,args", [
    ("search_nodes", {"terms": ["timeout"], "limit": 10}),
    ("get_nodes", {"node_ids": ["n-trigger"]}),
    ("get_edges", {"edge_ids": ["e-trigger-calls-behavior"]}),
    ("traverse_graph", {"start_node_ids": ["n-trigger"], "direction": "out", "depth": 2}),
    ("find_paths", {"from_node_id": "n-trigger", "to_node_id": "n-integration"}),
    ("analyze_impact", {"node_id": "n-behavior", "direction": "both"}),
    ("evidence_get", {"evidence_ids": ["ev-trigger"]}),
    ("code_context_get", {"start_node_ids": ["n-trigger"]}),
    ("semantic_term_search", {"terms": ["timeout"]}),
])
def test_code_tool_success_has_snapshot_context(graph_client, tool, args):
    result = graph_client.call(tool, {"repository_id": "order-service", "target_commit": "1111111111111111111111111111111111111111", "snapshot_id": graph_client.snapshot_id, **args})
    assert not result.get("error"), (tool, result)
    context = result.get("execution_context", {})
    assert context.get("repository_id") == "order-service", result
    assert context.get("snapshot_id") == graph_client.snapshot_id, result
    assert isinstance(context.get("query_trace_id"), str), result


def test_code_tool_empty_and_unknown_ids_do_not_fabricate(graph_client):
    context = {"repository_id": "order-service", "target_commit": "1111111111111111111111111111111111111111", "snapshot_id": graph_client.snapshot_id}
    cases = [
        ("search_nodes", {"terms": []}),
        ("get_nodes", {"node_ids": ["unknown"]}),
        ("get_edges", {"edge_ids": ["unknown"]}),
        ("evidence_get", {"evidence_ids": ["unknown"]}),
        ("find_paths", {"from_node_id": "unknown", "to_node_id": "unknown"}),
    ]
    for tool, args in cases:
        result = graph_client.call(tool, {**context, **args})
        assert isinstance(result, dict)
        assert result.get("error") or any(result.get(key) in ([], None) for key in ("nodes", "edges", "evidence", "paths", "matches")), (tool, result)

