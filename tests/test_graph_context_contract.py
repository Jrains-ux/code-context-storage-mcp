import pytest

from code_context_storage_mcp.router import ToolRouter
from code_context_storage_mcp.store import Store


COMMIT_A = "a" * 40
COMMIT_B = "b" * 40
CONTEXT_A = {"repository_id": "orders", "target_commit": COMMIT_A}


@pytest.fixture
def store(tmp_path):
    value = Store(tmp_path / "graph.db")
    yield value
    value.close()


def _evidence(evidence_id, commit=COMMIT_A):
    return {
        "evidence_id": evidence_id,
        "repository_id": "orders",
        "evidence_type": "source_range",
        "file_path": "orders.py",
        "start_line": 1,
        "end_line": 5,
        "source_revision": commit,
        "extractor": "test",
    }


def _node(node_id, kind, payload, evidence_id, sub_kind="method", commit=COMMIT_A):
    node = {
        "node_id": node_id,
        "repository_id": "orders",
        "target_commit": commit,
        "kind": kind,
        "sub_kind": sub_kind,
        "name": node_id,
        "qualified_name": f"Orders#{node_id}",
        "file_path": "orders.py",
        "start_line": 1,
        "end_line": 5,
        "language": "python",
        "payload": payload,
        "evidence_refs": [evidence_id],
    }
    if sub_kind in {"method", "constructor", "service_method"}:
        node["signature"] = "void run()"
    return node


def _edge(edge_id, from_node_id, to_node_id, edge_type, evidence_id):
    return {
        "edge_id": edge_id,
        "repository_id": "orders",
        "target_commit": COMMIT_A,
        "from_node_id": from_node_id,
        "to_node_id": to_node_id,
        "edge_type": edge_type,
        "semantics": {
            "summary": f"{from_node_id} {edge_type} {to_node_id}",
            "interaction_role": edge_type,
            "impact": "updates order processing",
        },
        "evidence_level": "ai_inferred",
        "is_heuristic": True,
        "evidence_refs": [evidence_id],
        "call_sites": [{"file_path": "orders.py", "start_line": 2, "end_line": 2}],
        "status": "active",
        "stale": False,
    }


def seed_graph(store):
    router = ToolRouter(store)
    evidence = [_evidence(f"ev-{node_id}") for node_id in ("timeout-trigger", "timeout-handler", "close-order", "order-row", "manual-close")]
    nodes = [
        _node("timeout-trigger", "Trigger", {"trigger_kind": "timeout"}, "ev-timeout-trigger", "event"),
        _node("timeout-handler", "Behavior", {"declaring_type": "Orders", "parameter_types": [], "return_type": "None"}, "ev-timeout-handler"),
        _node("close-order", "Behavior", {"declaring_type": "Orders", "parameter_types": [], "return_type": "None"}, "ev-close-order"),
        _node("order-row", "Data", {"data_kind": "entity"}, "ev-order-row", "entity"),
        _node("manual-close", "Trigger", {"trigger_kind": "manual"}, "ev-manual-close", "event"),
    ]
    router.dispatch("code_facts_commit", {"context": CONTEXT_A, "nodes": nodes, "evidence": evidence})
    edges = [
        _edge("edge-trigger-handler", "timeout-trigger", "timeout-handler", "consumes", "ev-timeout-handler"),
        _edge("edge-handler-close", "timeout-handler", "close-order", "calls", "ev-close-order"),
        _edge("edge-close-row", "close-order", "order-row", "writes", "ev-order-row"),
    ]
    router.dispatch("edge_batch_upsert", {"context": CONTEXT_A, "edges": edges})
    semantics = [
        {
            "semantic_id": "semantic-timeout",
            "node_id": "timeout-trigger",
            "repository_id": "orders",
            "target_commit": COMMIT_A,
            "summary": "timeout starts the close flow",
            "business_terms": [{"term": "timeout", "normalized_term": "timeout", "match_type": "exact", "evidence_refs": ["ev-timeout-trigger"]}],
            "semantic_source": "ai_inferred",
            "evidence_refs": ["ev-timeout-trigger"],
            "status": "candidate",
        }
    ]
    router.dispatch("node_semantic_batch_upsert", {"context": CONTEXT_A, "semantics": semantics})
    router.dispatch(
        "code_facts_commit",
        {
            "context": {"repository_id": "orders", "target_commit": COMMIT_B},
            "nodes": [_node("node-on-other-commit", "Trigger", {"trigger_kind": "timeout"}, "ev-other", "event", COMMIT_B)],
            "evidence": [_evidence("ev-other", COMMIT_B)],
        },
    )


def test_graph_context_returns_boolean_stale_for_node_semantics(store):
    seed_graph(store)
    router = ToolRouter(store)
    confirmed = router.dispatch("semantic_confirm", {
        "context": CONTEXT_A,
        "semantic_id": "semantic-timeout",
        "confirmed_by": "graph-contract-reviewer",
        "expected_version": 1,
    })
    assert confirmed["stale"] is False

    result = router.dispatch("graph_context_get", {
        **CONTEXT_A,
        "start_node_ids": ["timeout-trigger"],
        "direction": "out",
        "depth": 0,
        "include": ["node_semantics"],
    })
    semantics = [
        item for item in result["node_semantics"]
        if item["semantic_id"] == "semantic-timeout"
    ]
    assert len(semantics) == 1
    assert semantics[0]["status"] == "accepted"
    assert semantics[0]["stale"] is False


def test_graph_context_returns_design_aligned_subgraph(store):
    seed_graph(store)

    result = ToolRouter(store).dispatch("graph_context_get", {
        **CONTEXT_A,
        "start_node_ids": ["timeout-trigger"],
        "direction": "out",
        "depth": 2,
        "edge_types": ["consumes", "calls", "writes"],
        "node_budget": 10,
        "edge_budget": 10,
        "include": ["node_semantics", "evidence"],
    })

    assert result["entry_node_ids"] == ["timeout-trigger"]
    assert [node["depth"] for node in result["nodes"]] == [0, 1, 2]
    assert set(result["semantic_summary"]) == {"observed_triggers", "state_changes", "data_changes", "side_effects"}
    assert result["truncation_reason"] == "max_depth_reached"
    node_ids = {node["node_id"] for node in result["nodes"]}
    assert all(edge["from_node_id"] in node_ids and edge["to_node_id"] in node_ids for edge in result["edges"])
    assert {item["evidence_id"] for item in result["evidence"]} >= {"ev-timeout-trigger", "ev-timeout-handler", "ev-close-order"}


def test_graph_context_keeps_entry_nodes_and_never_returns_dangling_edges(store):
    seed_graph(store)
    result = ToolRouter(store).dispatch("graph_context_get", {
        **CONTEXT_A,
        "start_node_ids": ["timeout-trigger", "manual-close"],
        "direction": "out",
        "depth": 3,
        "node_budget": 2,
        "edge_budget": 1,
    })
    assert set(result["entry_node_ids"]) == {"timeout-trigger", "manual-close"}
    node_ids = {node["node_id"] for node in result["nodes"]}
    assert {"timeout-trigger", "manual-close"} <= node_ids
    assert all(edge["from_node_id"] in node_ids and edge["to_node_id"] in node_ids for edge in result["edges"])
    assert result["truncated"] is True
    assert result["truncation_reason"] in {"node_budget_exceeded", "edge_budget_exceeded"}


def test_graph_context_reports_missing_entry_without_cross_version_fallback(store):
    seed_graph(store)
    result = ToolRouter(store).dispatch("graph_context_get", {
        **CONTEXT_A,
        "start_node_ids": ["missing", "node-on-other-commit"],
        "direction": "out",
        "depth": 1,
    })
    assert result["missing_start_node_ids"] == ["missing", "node-on-other-commit"]
    assert result["nodes"] == []
    assert result["edges"] == []
