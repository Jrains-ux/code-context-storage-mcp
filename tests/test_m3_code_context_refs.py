import pytest

from code_context_storage_mcp.router import ToolRouter
from code_context_storage_mcp.store import Store
from code_context_storage_mcp.validators import ValidationError, validate_traversal_policy

COMMIT_A = "a" * 40
CONTEXT_A = {"repository_id": "orders", "target_commit": COMMIT_A}


@pytest.fixture
def store(tmp_path):
    value = Store(tmp_path / "code-context-refs.db")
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


def seed_refs_graph(store):
    router = ToolRouter(store)
    evidence = [_evidence(f"ev-{nid}") for nid in ("cc-start", "cc-end", "cc-other")]
    nodes = [
        _node("cc-start", "Trigger", "event", {"trigger_kind": "timeout"}),
        _node("cc-end", "Behavior", "method"),
        _node("cc-other", "Behavior", "method"),
    ]
    router.dispatch("code_facts_commit", {"context": CONTEXT_A, "nodes": nodes, "evidence": evidence})
    edges = [_edge("cc-e1", "cc-start", "cc-end", "consumes")]
    router.dispatch("edge_batch_upsert", {"context": CONTEXT_A, "edges": edges})


def seed_mapping_data(store):
    router = ToolRouter(store)
    evidence = [_evidence(f"ev-{nid}") for nid in ("cc-start", "cc-end", "cc-other")]
    nodes = [
        _node("cc-start", "Trigger", "event", {"trigger_kind": "timeout"}),
        _node("cc-end", "Behavior", "method"),
        _node("cc-other", "Behavior", "method"),
    ]
    router.dispatch("code_facts_commit", {"context": CONTEXT_A, "nodes": nodes, "evidence": evidence})
    edges = [_edge("cc-e1", "cc-start", "cc-end", "consumes")]
    router.dispatch("edge_batch_upsert", {"context": CONTEXT_A, "edges": edges})
    common = {"repository_id": "orders", "target_commit": COMMIT_A, "status": "candidate", "source": "ai_inferred", "evidence_refs": ["ev-cc-start"]}
    router.dispatch("business_directory_batch_upsert", {
        "context": CONTEXT_A,
        "scopes": [{**common, "scope_id": "orders", "name": "Orders", "summary": "order lifecycle"}],
        "domains": [{**common, "domain_id": "order.lifecycle", "scope_id": "orders", "name": "Order lifecycle", "summary": "order states"}],
        "concepts": [{**common, "concept_id": "order.lifecycle.close", "domain_id": "order.lifecycle", "name": "Close order", "normalized_name": "close order", "summary": "closing an order", "type": "flow", "aliases": [], "entry_rules": []}],
        "idempotency_key": "directory-cc",
    })
    router.dispatch("business_contexts_batch_upsert", {
        "context": CONTEXT_A,
        "contexts": [{
            "context_id": "cc-context-1",
            "concept_id": "order.lifecycle.close",
            "repository_id": "orders",
            "target_commit": COMMIT_A,
            "name": "cc-context-1",
            "summary": "close context",
            "trigger_node_ids": ["cc-start"],
            "evidence_refs": ["ev-cc-start"],
            "status": "candidate",
            "source": "ai_inferred",
        }],
        "idempotency_key": "contexts-cc",
    })
    mapping = {
        "mapping_id": "cc-mapping-1",
        "biz_id": "cc-mapping-1",
        "scope_id": "orders",
        "domain_id": "order.lifecycle",
        "concept_id": "order.lifecycle.close",
        "context_id": "cc-context-1",
        "repository_id": "orders",
        "target_commit": COMMIT_A,
        "document_type": "flow",
        "title": "cc-mapping-1",
        "requirement": "close order",
        "summary": "close flow",
        "preconditions": [],
        "trigger": {"type": "event"},
        "state_changes": [],
        "data_changes": [],
        "side_effects": [],
        "nodes": [{"node_id": "cc-start", "step_ids": ["cc-mapping-1-step-1"]}, {"node_id": "cc-end", "step_ids": ["cc-mapping-1-step-2"]}],
        "edges": [],
        "evidence_refs": ["ev-cc-start", "ev-cc-end"],
        "status": "accepted",
        "source": "ai_inferred",
        "created_at": "2026-01-01",
        "updated_at": "2026-01-01",
        "steps": [
            {"step_id": "cc-mapping-1-step-1", "order": 1, "node_ids": ["cc-start"], "edge_ids": [], "evidence_refs": ["ev-cc-start"], "source_read_refs": ["ev-cc-start"], "depends_on": [], "step_type": "trigger", "summary": "trigger close"},
            {"step_id": "cc-mapping-1-step-2", "order": 2, "node_ids": ["cc-end"], "edge_ids": [], "evidence_refs": ["ev-cc-end"], "source_read_refs": ["ev-cc-end"], "depends_on": ["cc-mapping-1-step-1"], "step_type": "action", "summary": "close order"},
        ],
    }
    router.dispatch("business_mappings_batch_upsert", {"context": CONTEXT_A, "mappings": [mapping], "idempotency_key": "mapping-cc"})


def seed_concept_two(store):
    router = ToolRouter(store)
    evidence = [_evidence(f"ev-{nid}") for nid in ("cn-a1", "cn-a2", "cn-b1")]
    nodes = [
        _node("cn-a1", "Behavior", "method", payload={"declaring_type": "Close", "parameter_types": [], "return_type": "None"}),
        _node("cn-a2", "Behavior", "method", payload={"declaring_type": "Close", "parameter_types": [], "return_type": "None"}),
        _node("cn-b1", "Behavior", "method", payload={"declaring_type": "Refund", "parameter_types": [], "return_type": "None"}),
    ]
    router.dispatch("code_facts_commit", {"context": CONTEXT_A, "nodes": nodes, "evidence": evidence})
    router.dispatch("node_semantic_batch_upsert", {
        "context": CONTEXT_A,
        "semantics": [
            {
                "semantic_id": "sem-cn-a1", "node_id": "cn-a1", "repository_id": "orders", "target_commit": COMMIT_A,
                "summary": "close behavior", "business_terms": [{"term": "close", "normalized_term": "close", "match_type": "exact", "evidence_refs": ["ev-cn-a1"]}],
                "semantic_source": "ai_inferred", "evidence_refs": ["ev-cn-a1"], "status": "candidate",
            },
            {
                "semantic_id": "sem-cn-a2", "node_id": "cn-a2", "repository_id": "orders", "target_commit": COMMIT_A,
                "summary": "close helper", "business_terms": [{"term": "close", "normalized_term": "close", "match_type": "exact", "evidence_refs": ["ev-cn-a2"]}],
                "semantic_source": "ai_inferred", "evidence_refs": ["ev-cn-a2"], "status": "candidate",
            },
            {
                "semantic_id": "sem-cn-b1", "node_id": "cn-b1", "repository_id": "orders", "target_commit": COMMIT_A,
                "summary": "refund behavior", "business_terms": [{"term": "refund", "normalized_term": "refund", "match_type": "exact", "evidence_refs": ["ev-cn-b1"]}],
                "semantic_source": "ai_inferred", "evidence_refs": ["ev-cn-b1"], "status": "candidate",
            },
        ],
        "idempotency_key": "semantics-cn",
    })
    common = {"repository_id": "orders", "target_commit": COMMIT_A, "status": "candidate", "source": "ai_inferred", "evidence_refs": ["ev-cn-a1"]}
    router.dispatch("business_directory_batch_upsert", {
        "context": CONTEXT_A,
        "scopes": [{**common, "scope_id": "orders", "name": "Orders", "summary": "order lifecycle"}],
        "domains": [{**common, "domain_id": "order.lifecycle", "scope_id": "orders", "name": "Order lifecycle", "summary": "order states"}],
        "concepts": [
            {**common, "concept_id": "order.lifecycle.close", "domain_id": "order.lifecycle", "name": "Close order", "normalized_name": "close order", "summary": "closing an order", "type": "flow", "aliases": [], "entry_rules": []},
            {**common, "concept_id": "order.lifecycle.refund", "domain_id": "order.lifecycle", "name": "Refund order", "normalized_name": "refund order", "summary": "refunding an order", "type": "flow", "aliases": [], "entry_rules": []},
        ],
        "idempotency_key": "directory-cn",
    })
    router.dispatch("business_contexts_batch_upsert", {
        "context": CONTEXT_A,
        "contexts": [
            {"context_id": "ctx-close", "concept_id": "order.lifecycle.close", "repository_id": "orders", "target_commit": COMMIT_A, "name": "ctx-close", "summary": "close context", "trigger_node_ids": ["cn-a1"], "evidence_refs": ["ev-cn-a1"], "status": "candidate", "source": "ai_inferred"},
            {"context_id": "ctx-refund", "concept_id": "order.lifecycle.refund", "repository_id": "orders", "target_commit": COMMIT_A, "name": "ctx-refund", "summary": "refund context", "trigger_node_ids": ["cn-b1"], "evidence_refs": ["ev-cn-b1"], "status": "candidate", "source": "ai_inferred"},
        ],
        "idempotency_key": "contexts-cn",
    })


def test_search_nodes_filters_by_concept_context(store):
    seed_concept_two(store)
    router = ToolRouter(store)
    all_result = router.dispatch("search_nodes", {**CONTEXT_A, "query_text": "close refund"})
    all_node_ids = {m["node_id"] for m in all_result["matches"]}
    assert "cn-a1" in all_node_ids or "cn-a2" in all_node_ids
    assert "cn-b1" in all_node_ids
    filtered_result = router.dispatch("search_nodes", {
        **CONTEXT_A,
        "query_text": "close refund",
        "filters": {"concept_id": "order.lifecycle.close"},
    })
    filtered_node_ids = {m["node_id"] for m in filtered_result["matches"]}
    assert "cn-b1" not in filtered_node_ids


def test_code_context_get_confirmed_refs_populated(store):
    seed_mapping_data(store)
    router = ToolRouter(store)
    result = router.dispatch("code_context_get", {
        **CONTEXT_A,
        "start_node_ids": ["cc-start"],
        "traversal_policy": {"max_depth": 2, "max_nodes": 10, "max_edges": 10},
        "context_id": "cc-context-1",
    })
    confirmed = result.get("confirmed_business_refs", [])
    assert len(confirmed) >= 1
    assert any(m.get("mapping_id") == "cc-mapping-1" for m in confirmed)
    assert result.get("candidate_structure", []) == []


def test_code_context_get_no_mappings_returns_empty_refs(store):
    seed_refs_graph(store)
    router = ToolRouter(store)
    result = router.dispatch("code_context_get", {
        **CONTEXT_A,
        "start_node_ids": ["cc-start"],
        "traversal_policy": {"max_depth": 2, "max_nodes": 10, "max_edges": 10},
    })
    assert result.get("confirmed_business_refs", []) == []
    assert result.get("candidate_structure", []) == []
    tg = result.get("temporary_graph", {})
    assert len(tg.get("nodes", [])) > 0


def test_traversal_policy_rejects_invalid_direction_template(store):
    with pytest.raises(ValidationError):
        validate_traversal_policy({"direction": "sideways"})
    with pytest.raises(ValidationError):
        validate_traversal_policy({"direction": "up"})
    with pytest.raises(ValidationError):
        validate_traversal_policy({"direction": 123})
    result = validate_traversal_policy({"direction": "out"})
    assert result["direction"] == "out"
    result = validate_traversal_policy({"direction": "in"})
    assert result["direction"] == "in"
    result = validate_traversal_policy({"direction": "both"})
    assert result["direction"] == "both"
