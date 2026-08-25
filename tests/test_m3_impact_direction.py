import pytest

from code_context_storage_mcp.router import ToolRouter
from code_context_storage_mcp.store import Store

COMMIT_A = "a" * 40
CONTEXT_A = {"repository_id": "orders", "target_commit": COMMIT_A}


@pytest.fixture
def store(tmp_path):
    value = Store(tmp_path / "impact-direction.db")
    yield value
    value.close()


def _evidence(evidence_id):
    return {
        "evidence_id": evidence_id,
        "repository_id": "orders",
        "evidence_type": "source_range",
        "file_path": "orders.py",
        "start_line": 1,
        "end_line": 5,
        "source_revision": COMMIT_A,
        "extractor": "test",
    }


def _node(node_id, kind="Behavior", sub_kind="method", payload=None):
    n = {
        "node_id": node_id,
        "repository_id": "orders",
        "target_commit": COMMIT_A,
        "kind": kind,
        "sub_kind": sub_kind,
        "name": node_id,
        "qualified_name": f"Orders#{node_id}",
        "file_path": "orders.py",
        "start_line": 1,
        "end_line": 5,
        "language": "python",
        "payload": payload or {"declaring_type": "Orders", "parameter_types": [], "return_type": "None"},
        "evidence_refs": [f"ev-{node_id}"],
    }
    if sub_kind in {"method", "constructor", "service_method"}:
        n["signature"] = "void run()"
    return n


def _edge(edge_id, from_node_id, to_node_id, edge_type="calls"):
    return {
        "edge_id": edge_id,
        "repository_id": "orders",
        "target_commit": COMMIT_A,
        "from_node_id": from_node_id,
        "to_node_id": to_node_id,
        "edge_type": edge_type,
        "semantics": {"summary": f"{from_node_id} {edge_type} {to_node_id}", "interaction_role": edge_type, "impact": "test"},
        "evidence_level": "ai_inferred",
        "is_heuristic": True,
        "evidence_refs": [f"ev-{from_node_id}"],
        "call_sites": [{"file_path": "orders.py", "start_line": 2, "end_line": 2}],
        "status": "active",
        "stale": False,
    }


def seed_impact_graph(store):
    router = ToolRouter(store)
    evidence = [_evidence(f"ev-{nid}") for nid in ("trigger-in", "handler-in", "order-in", "ext-in", "data-in", "caller-in")]
    nodes = [
        _node("trigger-in", "Trigger", "event", {"trigger_kind": "timeout"}),
        _node("caller-in", "Behavior", "method"),
        _node("handler-in", "Behavior", "method"),
        _node("order-in", "Behavior", "method"),
        _node("ext-in", "Integration", "service_method", {"integration_kind": "rest", "protocol": "https"}),
        _node("data-in", "Data", "entity", {"data_kind": "entity"}),
    ]
    router.dispatch("code_facts_commit", {"context": CONTEXT_A, "nodes": nodes, "evidence": evidence})
    edges = [
        _edge("ei-ti-hi", "trigger-in", "handler-in", "consumes"),
        _edge("ei-ci-hi", "caller-in", "handler-in", "calls"),
        _edge("ei-hi-oi", "handler-in", "order-in", "calls"),
        _edge("ei-hi-di", "handler-in", "data-in", "writes"),
        _edge("ei-hi-ei", "handler-in", "ext-in", "calls_external"),
    ]
    router.dispatch("edge_batch_upsert", {"context": CONTEXT_A, "edges": edges})


def test_analyze_impact_direction_in_returns_callers_only(store):
    seed_impact_graph(store)
    router = ToolRouter(store)
    result = router.dispatch("analyze_impact", {
        **CONTEXT_A,
        "start_node_ids": ["order-in"],
        "direction": "in",
        "traversal_policy": {"max_depth": 2, "max_nodes": 10, "max_edges": 10},
    })
    assert "handler-in" in result["callers"]
    assert result["callees"] == []


def test_analyze_impact_direction_both_returns_callers_and_callees(store):
    seed_impact_graph(store)
    router = ToolRouter(store)
    result = router.dispatch("analyze_impact", {
        **CONTEXT_A,
        "start_node_ids": ["handler-in"],
        "direction": "both",
        "traversal_policy": {"max_depth": 2, "max_nodes": 10, "max_edges": 10},
    })
    assert "caller-in" in result["callers"]
    assert "order-in" in result["callees"]
    assert "data-in" in result["data_dependencies"]
    assert "ext-in" in result["external_dependencies"]


def test_analyze_impact_classifies_edge_types_correctly(store):
    seed_impact_graph(store)
    router = ToolRouter(store)
    result = router.dispatch("analyze_impact", {
        **CONTEXT_A,
        "start_node_ids": ["handler-in"],
        "direction": "out",
        "traversal_policy": {"max_depth": 2, "max_nodes": 10, "max_edges": 10},
    })
    assert "order-in" in result["callees"]
    assert "data-in" in result["data_dependencies"]
    assert "ext-in" in result["external_dependencies"]
    assert len(set(result["callees"]) & set(result["data_dependencies"])) == 0
    assert len(set(result["callees"]) & set(result["external_dependencies"])) == 0
    assert len(set(result["data_dependencies"]) & set(result["external_dependencies"])) == 0
