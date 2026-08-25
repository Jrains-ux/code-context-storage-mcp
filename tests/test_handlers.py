import pytest

from code_context_storage_mcp.router import ToolRouter
from code_context_storage_mcp.store import Store
from code_context_storage_mcp.validators import ValidationError


@pytest.fixture
def router(tmp_path):
    store = Store(str(tmp_path / "db"))
    value = ToolRouter(store)
    yield value
    store.close()


def test_router_dispatches_code_fact_tools_to_code_fact_handler(router, monkeypatch):
    called = []
    monkeypatch.setattr(router.code_facts, "commit", lambda args: called.append(args) or {"committed": True})
    assert router.dispatch("code_facts_commit", {"context": {"repository_id": "r", "target_commit": "c"}}) == {"committed": True}
    assert called == [{"context": {"repository_id": "r", "target_commit": "c"}}]


def test_router_rejects_unknown_tool(router):
    with pytest.raises(ValidationError, match="unknown tool"):
        router.dispatch("not_a_tool", {})


def _confirmation_facts():
    context = {"repository_id": "repo", "target_commit": "commit-a"}
    evidence = {"evidence_id": "ev-a", "repository_id": "repo", "evidence_type": "source_range", "file_path": "src/payment.py", "start_line": 1, "end_line": 2, "source_revision": "commit-a", "extractor": "test"}
    node = {"node_id": "node-a", "repository_id": "repo", "target_commit": "commit-a", "kind": "Behavior", "name": "pay", "qualified_name": "Payment#pay", "file_path": "src/payment.py", "start_line": 1, "end_line": 2, "language": "python", "payload": {"declaring_type": "Payment", "parameter_types": [], "return_type": "None"}, "evidence_refs": ["ev-a"]}
    semantic = {"semantic_id": "semantic-a", "node_id": "node-a", "repository_id": "repo", "target_commit": "commit-a", "summary": "payment", "business_terms": [{"term": "payment", "normalized_term": "payment", "match_type": "exact", "evidence_refs": ["ev-a"]}], "semantic_source": "ai_inferred", "evidence_refs": ["ev-a"], "status": "candidate"}
    return context, evidence, node, semantic


def test_semantic_confirmation_is_candidate_only_and_cas(router):
    context, evidence, node, semantic = _confirmation_facts()
    router.dispatch("code_facts_commit", {"context": context, "nodes": [node], "evidence": [evidence]})
    router.dispatch("node_semantic_batch_upsert", {"context": context, "semantics": [semantic]})
    accepted = router.dispatch("semantic_confirm", {"context": context, "semantic_id": "semantic-a", "confirmed_by": "reviewer-1", "expected_version": 1})
    assert accepted["status"] == "accepted"
    assert accepted["stale"] is False
    assert accepted["version"] == 2
    with pytest.raises(ValidationError, match="version"):
        router.dispatch("semantic_confirm", {"context": context, "semantic_id": "semantic-a", "confirmed_by": "reviewer-2", "expected_version": 1})


def test_edge_and_semantic_evidence_refs_are_closed(router):
    context, evidence, node, semantic = _confirmation_facts()
    router.dispatch("code_facts_commit", {"context": context, "nodes": [node], "evidence": [evidence]})
    missing = {**semantic, "evidence_refs": ["missing"], "business_terms": [{**semantic["business_terms"][0], "evidence_refs": ["missing"]}]}
    with pytest.raises(ValidationError, match="evidence_refs"):
        router.dispatch("node_semantic_validate", {"context": context, "semantics": [missing]})
