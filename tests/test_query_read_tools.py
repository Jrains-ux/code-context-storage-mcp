import copy

import pytest

from code_context_storage_mcp.router import ToolRouter
from code_context_storage_mcp.store import Store
from code_context_storage_mcp.validators import ValidationError
from tests.test_graph_context_contract import CONTEXT_A as GRAPH_CONTEXT, seed_graph


COMMIT_A = "commit-a"
COMMIT_B = "commit-b"


@pytest.fixture
def store(tmp_path):
    value = Store(tmp_path / "query.db")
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


def _node(node_id, commit=COMMIT_A, file_path="orders.py"):
    return {
        "node_id": node_id,
        "repository_id": "orders",
        "target_commit": commit,
        "kind": "Behavior",
        "sub_kind": "method",
        "name": node_id,
        "qualified_name": f"Orders#{node_id}",
        "signature": "void run()",
        "file_path": file_path,
        "start_line": 1,
        "end_line": 5,
        "language": "python",
        "payload": {"declaring_type": "Orders", "parameter_types": [], "return_type": "None"},
        "evidence_refs": [f"ev-{node_id}"],
    }


def _semantic(semantic_id, node_id, terms, commit=COMMIT_A, status="candidate"):
    return {
        "semantic_id": semantic_id,
        "node_id": node_id,
        "repository_id": "orders",
        "target_commit": commit,
        "summary": "order close behavior",
        "business_terms": [
            {"term": term, "normalized_term": term, "match_type": "exact", "evidence_refs": [f"ev-{node_id}"]}
            for term in terms
        ],
        "semantic_source": "ai_inferred",
        "evidence_refs": [f"ev-{node_id}"],
        "status": status,
    }


def _directory(commit=COMMIT_A):
    common = {"repository_id": "orders", "target_commit": commit, "status": "candidate", "source": "ai_inferred", "evidence_refs": ["ev-timeout-handler-a"]}
    return {
        "scopes": [{**common, "scope_id": "orders", "name": "Orders", "summary": "order lifecycle"}],
        "domains": [{**common, "domain_id": "order.lifecycle", "scope_id": "orders", "name": "Order lifecycle", "summary": "order states"}],
        "concepts": [{**common, "concept_id": "order.lifecycle.close", "domain_id": "order.lifecycle", "name": "Close order", "normalized_name": "close order", "summary": "closing an order"}],
    }


def _context(context_id, nodes, commit=COMMIT_A):
    return {
        "context_id": context_id,
        "concept_id": "order.lifecycle.close",
        "repository_id": "orders",
        "target_commit": commit,
        "name": context_id,
        "summary": "close order context",
        "trigger_node_ids": [nodes[0]],
        "evidence_refs": [f"ev-{nodes[0]}"],
        "status": "candidate",
        "source": "ai_inferred",
    }


def _mapping(mapping_id, context_id, nodes, commit=COMMIT_A):
    steps = [
        {"step_id": f"{mapping_id}-step-1", "order": 1, "node_ids": [nodes[0]], "edge_ids": [], "evidence_refs": [f"ev-{nodes[0]}"], "source_read_refs": [f"ev-{nodes[0]}"], "depends_on": [], "step_type": "trigger", "summary": "find order"},
        {"step_id": f"{mapping_id}-step-2", "order": 2, "node_ids": [nodes[-1]], "edge_ids": [], "evidence_refs": [f"ev-{nodes[-1]}"], "source_read_refs": [f"ev-{nodes[-1]}"], "depends_on": [f"{mapping_id}-step-1"], "step_type": "action", "summary": "close order"},
    ]
    return {
        "mapping_id": mapping_id, "biz_id": mapping_id, "scope_id": "orders", "domain_id": "order.lifecycle", "concept_id": "order.lifecycle.close", "context_id": context_id,
        "repository_id": "orders", "target_commit": commit, "document_type": "flow", "title": mapping_id, "requirement": "close order", "summary": "close flow",
        "preconditions": [], "trigger": {"type": "event"}, "state_changes": [], "data_changes": [], "side_effects": [],
        "nodes": [{"node_id": nodes[0], "step_ids": [steps[0]["step_id"]]}, {"node_id": nodes[-1], "step_ids": [steps[1]["step_id"]]}],
        "edges": [], "evidence_refs": [f"ev-{nodes[0]}", f"ev-{nodes[-1]}"], "status": "accepted", "source": "ai_inferred", "created_at": "2026-01-01", "updated_at": "2026-01-01", "steps": steps,
    }


def seed_query_data(store):
    router = ToolRouter(store)
    for node_id in ("timeout-handler-a", "close-if-unpaid", "manual-close"):
        router.dispatch("code_facts_commit", {"context": {"repository_id": "orders", "target_commit": COMMIT_A}, "nodes": [_node(node_id)], "evidence": [_evidence(f"ev-{node_id}")]})
    router.dispatch("code_facts_commit", {"context": {"repository_id": "orders", "target_commit": COMMIT_B}, "nodes": [_node("timeout-handler-b", COMMIT_B)], "evidence": [_evidence("ev-timeout-handler-b", COMMIT_B)]})
    router.dispatch("node_semantic_batch_upsert", {"context": {"repository_id": "orders", "target_commit": COMMIT_A}, "semantics": [_semantic("semantic-timeout", "timeout-handler-a", ["timeout close"]), _semantic("semantic-manual", "manual-close", ["manual close"])], "idempotency_key": "semantics-a"})
    router.dispatch("node_semantic_batch_upsert", {"context": {"repository_id": "orders", "target_commit": COMMIT_B}, "semantics": [_semantic("semantic-timeout-b", "timeout-handler-b", ["timeout close"], COMMIT_B)], "idempotency_key": "semantics-b"})
    directory = _directory()
    router.dispatch("business_directory_batch_upsert", {"context": {"repository_id": "orders", "target_commit": COMMIT_A}, **directory, "idempotency_key": "directory-a"})
    contexts = [_context("unpaid-order-timeout", ["timeout-handler-a", "close-if-unpaid"]), _context("user-manual-close", ["manual-close", "close-if-unpaid"])]
    router.dispatch("business_contexts_batch_upsert", {"context": {"repository_id": "orders", "target_commit": COMMIT_A}, "contexts": contexts, "idempotency_key": "contexts-a"})
    mappings = [_mapping("mapping-timeout-close", "unpaid-order-timeout", ["timeout-handler-a", "close-if-unpaid"]), _mapping("mapping-manual-close", "user-manual-close", ["manual-close", "close-if-unpaid"])]
    for mapping in mappings:
        router.dispatch("business_mappings_batch_upsert", {"context": {"repository_id": "orders", "target_commit": COMMIT_A}, "mappings": [mapping], "idempotency_key": mapping["mapping_id"]})
    store.db.execute("UPDATE biz_mapping SET status='accepted' WHERE mapping_id='mapping-timeout-close'")
    store.db.commit()


def test_semantic_term_search_is_commit_isolated_and_reports_source(store):
    seed_query_data(store)
    result = ToolRouter(store).dispatch("semantic_term_search", {"repository_id": "orders", "target_commit": COMMIT_A, "terms": ["timeout close"], "include_statuses": ["candidate", "accepted"], "limit": 20})
    assert [item["node_id"] for item in result["matches"]] == ["timeout-handler-a"]
    assert result["matches"][0]["semantic_status"] == "candidate"
    assert result["matches"][0]["semantic_source"] == "ai_inferred"
    assert result["target_commit"] == COMMIT_A
    assert ToolRouter(store).dispatch("semantic_term_search", {"repository_id": "orders", "target_commit": COMMIT_B, "terms": ["timeout close"]})["matches"] == []


def test_query_read_tools_return_complete_snapshot_and_apply_filters(store):
    seed_query_data(store)
    router = ToolRouter(store)
    directory = router.dispatch("business_directory_get", {"repository_id": "orders", "target_commit": COMMIT_A, "domain_id": "order.lifecycle"})
    assert directory["repository_id"] == "orders" and directory["target_commit"] == COMMIT_A
    assert [item["domain_id"] for item in directory["domains"]] == ["order.lifecycle"]
    contexts = router.dispatch("business_context_list", {"repository_id": "orders", "target_commit": COMMIT_A, "concept_id": "order.lifecycle.close"})
    assert [item["context_id"] for item in contexts["contexts"]] == ["unpaid-order-timeout", "user-manual-close"]
    mappings = router.dispatch("business_mapping_list", {"repository_id": "orders", "target_commit": COMMIT_A, "context_id": "unpaid-order-timeout", "document_type": "flow"})
    assert mappings["mappings"][0]["mapping_id"] == "mapping-timeout-close"
    assert [step["order"] for step in mappings["mappings"][0]["steps"]] == [1, 2]
    assert mappings["mappings"][0]["nodes"] == ["timeout-handler-a", "close-if-unpaid"]


def test_query_reads_report_missing_objects_and_validation_errors(store):
    router = ToolRouter(store)
    with pytest.raises(ValidationError, match="published snapshot"):
        router.dispatch("semantic_term_search", {"repository_id": "orders", "target_commit": COMMIT_A, "terms": ["missing"]})
    with pytest.raises(ValidationError, match="published snapshot"):
        router.dispatch("business_context_list", {"repository_id": "orders", "target_commit": COMMIT_A})
    with pytest.raises(ValidationError, match="published snapshot"):
        router.dispatch("business_mapping_list", {"repository_id": "orders", "target_commit": COMMIT_A, "context_id": "missing"})
    with pytest.raises(ValidationError):
        router.dispatch("semantic_term_search", {"repository_id": "orders", "target_commit": COMMIT_A, "terms": [], "limit": 0})


def test_query_reads_do_not_mutate_storage(store):
    seed_query_data(store)
    tables = ("node", "semantic_term_index", "business_context", "biz_mapping", "biz_mapping_step")
    before = {table: store.db.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0] for table in tables}
    router = ToolRouter(store)
    router.dispatch("semantic_term_search", {"repository_id": "orders", "target_commit": COMMIT_A, "terms": ["close"]})
    router.dispatch("business_directory_get", {"repository_id": "orders", "target_commit": COMMIT_A})
    router.dispatch("business_context_list", {"repository_id": "orders", "target_commit": COMMIT_A})
    router.dispatch("business_mapping_list", {"repository_id": "orders", "target_commit": COMMIT_A, "context_id": "unpaid-order-timeout"})
    after = {table: store.db.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0] for table in tables}
    assert after == before


def test_get_edges_filters_and_preserves_commit_isolation(store):
    seed_graph(store)
    router = ToolRouter(store)

    all_edges = router.dispatch("get_edges", GRAPH_CONTEXT)
    assert [edge["edge_id"] for edge in all_edges["edges"]] == [
        "edge-close-row", "edge-handler-close", "edge-trigger-handler",
    ]

    filtered = router.dispatch("get_edges", {
        **GRAPH_CONTEXT,
        "from_node_ids": ["timeout-handler"],
        "edge_types": ["calls"],
    })
    assert [edge["edge_id"] for edge in filtered["edges"]] == ["edge-handler-close"]

    missing = router.dispatch("get_edges", {**GRAPH_CONTEXT, "edge_ids": ["missing-edge"]})
    assert missing["edges"] == []
    assert missing["missing_edge_ids"] == ["missing-edge"]
