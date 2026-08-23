import asyncio

from code_context_storage_mcp.fastmcp_server import create_mcp_server


EXPECTED_TOOLS = {
    "code_facts_validate",
    "code_facts_commit",
    "edge_validate",
    "edge_batch_upsert",
    "node_semantic_validate",
    "node_semantic_batch_upsert",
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
}


def test_fastmcp_registers_all_storage_tools():
    server = create_mcp_server(object())

    tools = asyncio.run(server.list_tools())

    assert {tool.name for tool in tools} == EXPECTED_TOOLS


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

    assert result.structured_content == {"ok": True}
    assert called == [(
        "node_batch_get",
        {"repository_id": "r", "target_commit": "c", "node_ids": []},
    )]
