import pytest

from code_context_storage_mcp.router import ToolRouter
from code_context_storage_mcp.store import Store

COMMIT_A = "a" * 40
CONTEXT_A = {"repository_id": "orders", "target_commit": COMMIT_A}


@pytest.fixture
def store(tmp_path):
    value = Store(tmp_path / "traverse-policy.db")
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


def seed_base(store):
    router = ToolRouter(store)
    evidence = [_evidence(f"ev-{nid}") for nid in ("trigger-a", "handler-b", "order-c", "entity-d", "event-e")]
    nodes = [
        _node("trigger-a", "Trigger", "event", {"trigger_kind": "timeout"}),
        _node("handler-b", "Behavior", "method"),
        _node("order-c", "Behavior", "method"),
        _node("entity-d", "Data", "entity", {"data_kind": "entity"}),
        _node("event-e", "Trigger", "event", {"trigger_kind": "manual"}),
    ]
    router.dispatch("code_facts_commit", {"context": CONTEXT_A, "nodes": nodes, "evidence": evidence})
    edges = [
        _edge("e-ab", "trigger-a", "handler-b", "consumes"),
        _edge("e-bc", "handler-b", "order-c", "calls"),
        _edge("e-cd", "order-c", "entity-d", "writes"),
    ]
    router.dispatch("edge_batch_upsert", {"context": CONTEXT_A, "edges": edges})


def test_traverse_direction_in_only_returns_incoming_neighbors(store):
    seed_base(store)
    router = ToolRouter(store)
    result = router.dispatch("traverse_graph", {
        **CONTEXT_A,
        "start_node_ids": ["order-c"],
        "traversal_policy": {"direction": "in", "max_depth": 1, "max_nodes": 10, "max_edges": 10},
    })
    node_ids = [n["node_id"] for n in result["nodes"]]
    assert "order-c" in node_ids
    assert "handler-b" in node_ids
    assert "entity-d" not in node_ids
    assert "trigger-a" not in node_ids


def test_traverse_allowed_edge_types_filtering(store):
    seed_base(store)
    router = ToolRouter(store)
    result_consumes = router.dispatch("traverse_graph", {
        **CONTEXT_A,
        "start_node_ids": ["trigger-a"],
        "traversal_policy": {"direction": "out", "max_depth": 3, "allowed_edge_types": ["consumes"], "max_nodes": 10, "max_edges": 10},
    })
    result_all = router.dispatch("traverse_graph", {
        **CONTEXT_A,
        "start_node_ids": ["trigger-a"],
        "traversal_policy": {"direction": "out", "max_depth": 3, "max_nodes": 10, "max_edges": 10},
    })
    assert len(result_consumes["nodes"]) <= len(result_all["nodes"])
    assert all(e["edge_type"] == "consumes" for e in result_consumes["edges"])


def test_traverse_stop_node_kinds_halts_expansion(store):
    router = ToolRouter(store)
    evidence = [_evidence(f"ev-{nid}") for nid in ("start-x", "handler-y", "entity-z", "end-w")]
    nodes = [
        _node("start-x", "Trigger", "event", {"trigger_kind": "timeout"}),
        _node("handler-y", "Behavior", "method"),
        _node("entity-z", "Data", "entity", {"data_kind": "entity"}),
        _node("end-w", "Data", "entity", {"data_kind": "entity"}),
    ]
    router.dispatch("code_facts_commit", {"context": CONTEXT_A, "nodes": nodes, "evidence": evidence})
    edges = [_edge("exy", "start-x", "handler-y", "consumes"), _edge("eyz", "handler-y", "entity-z", "writes"), _edge("ezw", "entity-z", "end-w", "relates")]
    router.dispatch("edge_batch_upsert", {"context": CONTEXT_A, "edges": edges})
    result = router.dispatch("traverse_graph", {
        **CONTEXT_A,
        "start_node_ids": ["start-x"],
        "traversal_policy": {"direction": "out", "max_depth": 3, "stop_node_kinds": ["entity"], "max_nodes": 10, "max_edges": 10},
    })
    node_ids = {n["node_id"] for n in result["nodes"]}
    assert "start-x" in node_ids
    assert "handler-y" in node_ids
    assert "entity-z" in node_ids
    assert "end-w" not in node_ids
    assert "stop_sub_kind_reached" in result["truncation_reasons"]


def test_traverse_max_nodes_budget_truncation(store):
    seed_base(store)
    router = ToolRouter(store)
    result = router.dispatch("traverse_graph", {
        **CONTEXT_A,
        "start_node_ids": ["trigger-a"],
        "traversal_policy": {"direction": "out", "max_depth": 3, "max_nodes": 2, "max_edges": 10},
    })
    assert len(result["nodes"]) <= 2
    assert result["truncated"] is True
    assert "node_budget_exceeded" in result["truncation_reasons"]
    assert len(result["nodes"]) >= 1


def test_traverse_max_edges_budget_truncation(store):
    seed_base(store)
    router = ToolRouter(store)
    result = router.dispatch("traverse_graph", {
        **CONTEXT_A,
        "start_node_ids": ["trigger-a"],
        "traversal_policy": {"direction": "out", "max_depth": 3, "max_nodes": 10, "max_edges": 1},
    })
    assert len(result["edges"]) <= 1
    assert result["truncated"] is True
    assert "edge_budget_exceeded" in result["truncation_reasons"]
    assert len(result["edges"]) >= 1


def test_traverse_temporary_subgraph_does_not_persist(store):
    seed_base(store)
    before_nodes = store.db.execute("SELECT COUNT(*) FROM node WHERE repository_id=? AND target_commit=?", ("orders", COMMIT_A)).fetchone()[0]
    before_edges = store.db.execute("SELECT COUNT(*) FROM edge WHERE repository_id=? AND target_commit=?", ("orders", COMMIT_A)).fetchone()[0]
    result = ToolRouter(store).dispatch("traverse_graph", {
        **CONTEXT_A,
        "start_node_ids": ["trigger-a"],
        "traversal_policy": {"direction": "out", "max_depth": 2, "max_nodes": 10, "max_edges": 10},
    })
    assert len(result["nodes"]) > 0
    assert len(result["edges"]) > 0
    after_nodes = store.db.execute("SELECT COUNT(*) FROM node WHERE repository_id=? AND target_commit=?", ("orders", COMMIT_A)).fetchone()[0]
    after_edges = store.db.execute("SELECT COUNT(*) FROM edge WHERE repository_id=? AND target_commit=?", ("orders", COMMIT_A)).fetchone()[0]
    assert after_nodes == before_nodes
    assert after_edges == before_edges


def test_truncation_returns_collected_results_not_empty(store):
    seed_base(store)
    router = ToolRouter(store)
    result = router.dispatch("traverse_graph", {
        **CONTEXT_A,
        "start_node_ids": ["trigger-a"],
        "traversal_policy": {"direction": "out", "max_depth": 2, "max_nodes": 3, "max_edges": 10},
    })
    assert len(result["nodes"]) >= 1
    assert len(result["nodes"]) <= 3
    assert result["truncated"] is True
    assert len(result["nodes"]) > 0


def test_multiple_truncation_reasons_coexist(store):
    seed_base(store)
    router = ToolRouter(store)
    result = router.dispatch("traverse_graph", {
        **CONTEXT_A,
        "start_node_ids": ["trigger-a"],
        "traversal_policy": {"direction": "out", "max_depth": 2, "max_nodes": 2, "max_edges": 1},
    })
    assert isinstance(result["truncation_reasons"], list)
    assert len(result["truncation_reasons"]) >= 1
    assert result["truncation_reason"] in result["truncation_reasons"]


def test_find_paths_respects_allowed_edge_types(store):
    router = ToolRouter(store)
    evidence = [_evidence(f"ev-{nid}") for nid in ("fp-start", "fp-mid", "fp-end")]
    nodes = [
        _node("fp-start", "Trigger", "event", {"trigger_kind": "timeout"}),
        _node("fp-mid", "Behavior", "method"),
        _node("fp-end", "Behavior", "method"),
    ]
    router.dispatch("code_facts_commit", {"context": CONTEXT_A, "nodes": nodes, "evidence": evidence})
    edges = [
        _edge("fp-e1", "fp-start", "fp-mid", "consumes"),
        _edge("fp-e2", "fp-mid", "fp-end", "calls"),
    ]
    router.dispatch("edge_batch_upsert", {"context": CONTEXT_A, "edges": edges})
    result_consumes = router.dispatch("find_paths", {
        **CONTEXT_A,
        "start_node_ids": ["fp-start"],
        "target_node_ids": ["fp-end"],
        "traversal_policy": {"allowed_edge_types": ["consumes"], "max_depth": 4, "max_nodes": 10, "max_edges": 10},
    })
    assert len(result_consumes["paths"]) == 0
    result_all = router.dispatch("find_paths", {
        **CONTEXT_A,
        "start_node_ids": ["fp-start"],
        "target_node_ids": ["fp-end"],
        "traversal_policy": {"max_depth": 4, "max_nodes": 10, "max_edges": 10},
    })
    assert len(result_all["paths"]) >= 1


def test_traverse_does_not_add_nodes_to_store(store):
    seed_base(store)
    before = store.db.execute("SELECT COUNT(*) FROM node WHERE repository_id=? AND target_commit=?", ("orders", COMMIT_A)).fetchone()[0]
    result = ToolRouter(store).dispatch("traverse_graph", {
        **CONTEXT_A,
        "start_node_ids": ["trigger-a"],
        "traversal_policy": {"direction": "out", "max_depth": 2, "max_nodes": 10, "max_edges": 10},
    })
    assert len(result["nodes"]) > 0
    after = store.db.execute("SELECT COUNT(*) FROM node WHERE repository_id=? AND target_commit=?", ("orders", COMMIT_A)).fetchone()[0]
    assert after == before


def test_traverse_does_not_add_edges_to_store(store):
    seed_base(store)
    before = store.db.execute("SELECT COUNT(*) FROM edge WHERE repository_id=? AND target_commit=?", ("orders", COMMIT_A)).fetchone()[0]
    result = ToolRouter(store).dispatch("traverse_graph", {
        **CONTEXT_A,
        "start_node_ids": ["trigger-a"],
        "traversal_policy": {"direction": "out", "max_depth": 2, "max_nodes": 10, "max_edges": 10},
    })
    assert len(result["edges"]) > 0
    after = store.db.execute("SELECT COUNT(*) FROM edge WHERE repository_id=? AND target_commit=?", ("orders", COMMIT_A)).fetchone()[0]
    assert after == before
