import asyncio

from code_context_storage_mcp.fastmcp_server import create_mcp_server
from code_context_storage_mcp.tool_definitions import TOOL_DEFINITIONS
from code_context_storage_mcp.contracts import CANONICAL_TOOLS, TOOLS


EXPECTED_TOOLS = set(TOOLS) | set(CANONICAL_TOOLS)
EXPECTED_LEGACY_TOOLS = {
    "code_facts_validate",
    "code_facts_commit",
    "edge_validate",
    "edge_batch_upsert",
    "node_semantic_validate",
    "node_semantic_batch_upsert",
    "semantic_confirm",
    "semantic_fts_rebuild",
    "node_batch_get",
    "evidence_batch_get",
    "graph_context_get",
    "business_candidates_validate",
    "business_directory_batch_upsert",
    "business_contexts_batch_upsert",
    "business_mappings_validate",
    "business_mappings_batch_upsert",
    "business_coverage_record",
    "business_directory_get",
    "business_context_list",
    "business_mapping_list",
    "semantic_term_search",
    "search_nodes",
    "traverse_graph",
    "find_paths",
    "analyze_impact",
    "code_context_get",
    "update",
    "detect_conflicts",
    "check_coverage",
    "publish",
    "job",
    "status",
}


def test_fastmcp_registers_all_storage_tools():
    server = create_mcp_server(object())

    tools = asyncio.run(server.list_tools())

    assert {tool.name for tool in tools} == EXPECTED_TOOLS
    for tool in tools:
        expected = TOOL_DEFINITIONS[tool.name]["inputSchema"]
        assert tool.parameters["required"] == expected["required"]
        assert set(tool.parameters["properties"]) == set(expected["properties"])
    by_name = {tool.name: tool for tool in tools}
    assert "terms" in by_name["semantic_term_search"].parameters["required"]
    assert "context_id" in by_name["business_mapping_list"].parameters["properties"]


def test_graph_context_schema_exposes_bounded_subgraph_contract():
    schema = TOOL_DEFINITIONS["graph_context_get"]["inputSchema"]
    properties = schema["properties"]
    assert properties["start_node_ids"]["minItems"] == 1
    assert properties["depth"]["maximum"] == 10
    assert properties["node_budget"]["maximum"] == 1000
    assert properties["edge_budget"]["maximum"] == 2000
    assert properties["include"]["items"]["enum"] == ["node_semantics", "evidence"]
    assert "stop_sub_kinds" in properties


def test_fastmcp_tool_calls_router(monkeypatch):
    server = create_mcp_server(object())
    called = []
    monkeypatch.setattr(
        server.router,
        "dispatch",
        lambda name, arguments: called.append((name, arguments)) or {"ok": True},
    )

    result = asyncio.run(
        server.call_tool(
            "node_batch_get",
            {"repository_id": "r", "target_commit": "c", "node_ids": []},
        )
    )

    assert result.structured_content["ok"] is True
    assert result.structured_content["schema_version"] == "mcp.v2"
    assert result.structured_content["tool_version"] == "code-context-mcp/2.0"
    assert called == [(
        "node_batch_get",
        {"repository_id": "r", "target_commit": "c", "node_ids": []},
    )]
