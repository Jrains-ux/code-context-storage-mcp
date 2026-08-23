import pytest

from code_context_storage_mcp.router import ToolRouter
from code_context_storage_mcp.store import Store
from tests.test_graph_context_contract import CONTEXT_A, seed_graph


@pytest.fixture
def store(tmp_path):
    value = Store(tmp_path / "query-analysis.db")
    yield value
    value.close()


def test_formal_query_tools_are_registered_and_dispatchable(store):
    router = ToolRouter(store)
    assert {"search_nodes", "traverse_graph", "find_paths", "analyze_impact", "code_context_get"} <= set(router._mapping)
    seed_graph(store)
    valid = {
        "search_nodes": {**CONTEXT_A, "terms": ["timeout"]},
        "traverse_graph": {**CONTEXT_A, "start_node_ids": ["timeout-trigger"]},
        "find_paths": {**CONTEXT_A, "start_node_ids": ["timeout-trigger"], "target_node_ids": ["close-order"]},
        "analyze_impact": {**CONTEXT_A, "start_node_ids": ["timeout-handler"]},
        "code_context_get": {**CONTEXT_A, "start_node_ids": ["timeout-trigger"]},
    }
    for name, arguments in valid.items():
        assert router.dispatch(name, arguments) is not None


def test_search_nodes_returns_stable_aggregated_contract(store):
    seed_graph(store)
    result = ToolRouter(store).dispatch("search_nodes", {**CONTEXT_A, "query_text": "timeout starts"})
    assert result["normalized_terms"] == ["timeout", "starts"]
    assert {"normalized_terms", "matched_terms", "match_reasons", "semantic_ids", "business_refs", "evidence_refs", "total", "truncated", "retrieval_stage", "execution_context"} <= set(result)
    assert result["matches"][0]["score"] == len(result["matches"][0]["matched_terms"])
    assert "confidence" not in result["matches"][0]


def test_traversal_policy_normalizes_legacy_fields_and_reports_depth(store):
    seed_graph(store)
    result = ToolRouter(store).dispatch("traverse_graph", {**CONTEXT_A, "start_node_ids": ["timeout-trigger"], "traversal_policy": {"depth": 1, "edge_types": ["consumes", "calls"]}})
    assert result["truncated"] is True
    assert "max_depth_reached" in result["truncation_reasons"]
    with pytest.raises(Exception):
        ToolRouter(store).dispatch("traverse_graph", {**CONTEXT_A, "start_node_ids": ["timeout-trigger"], "traversal_policy": {"max_depth": 11}})
    with pytest.raises(Exception):
        ToolRouter(store).dispatch("traverse_graph", {**CONTEXT_A, "start_node_ids": ["timeout-trigger"], "execution_context": {"repository_id": "orders", "snapshot_id": "b" * 40, "source_revision": "b" * 40}})


def test_paths_impact_and_code_context_are_layered_reads(store):
    seed_graph(store)
    router = ToolRouter(store)
    path = router.dispatch("find_paths", {**CONTEXT_A, "start_node_ids": ["timeout-trigger"], "target_node_ids": ["order-row"], "traversal_policy": {"allowed_edge_types": ["consumes", "calls", "writes"], "max_depth": 4}})
    assert path["paths"][0]["node_ids"] == ["timeout-trigger", "timeout-handler", "close-order", "order-row"]
    impact = router.dispatch("analyze_impact", {**CONTEXT_A, "start_node_ids": ["timeout-handler"], "direction": "out"})
    assert "close-order" in impact["callees"]
    context = router.dispatch("code_context_get", {**CONTEXT_A, "start_node_ids": ["timeout-trigger"]})
    assert context["temporary_graph"]["nodes"]
