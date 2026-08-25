import hashlib

import pytest

from code_context_storage_mcp.contracts import NODE_KINDS
from code_context_storage_mcp.services.semantic_index import SemanticIndex
from code_context_storage_mcp.store import Store
from code_context_storage_mcp.validators import (
    ValidationError,
    validate_edge,
    validate_evidence,
    validate_node,
    validate_semantic,
    validate_snapshot_transition,
)
from tests.fixtures.phase_0_4_fixture import phase_statuses

CONTEXT = {"repository_id": "repo", "target_commit": "commit-a"}

MINIMAL_PAYLOADS = {
    "Contract": {"contract_kind": "rest_controller", "protocol": "http", "operation": "POST /orders"},
    "Trigger": {"trigger_kind": "schedule"},
    "Behavior": {"declaring_type": "OrderService", "parameter_types": ["String"], "return_type": "void"},
    "Data": {"data_kind": "table"},
    "State": {"state_kind": "lifecycle", "values": ["open", "closed"]},
    "Integration": {"integration_kind": "http_client", "protocol": "http"},
}


def _node(kind, payload, **overrides):
    node = {
        "node_id": f"node-{kind}", "repository_id": "repo", "kind": kind, "name": "n",
        "qualified_name": f"Type#{kind}", "file_path": "src/Type.java", "start_line": 1,
        "end_line": 2, "language": "java", "payload": dict(payload), "evidence_refs": ["ev-1"],
    }
    node.update(overrides)
    return node


def _edge(**overrides):
    edge = {
        "edge_id": "edge-1", "repository_id": "repo", "from_node_id": "caller",
        "to_node_id": "callee", "edge_type": "calls",
        "semantics": {"summary": "pay calls ledger", "interaction_role": "sync call", "impact": "ledger update"},
        "evidence_level": "observed", "is_heuristic": False, "evidence_refs": ["ev-1"],
        "call_sites": [{"file_path": "src/Pay.java", "line": 10}],
        "status": "active", "stale": False,
    }
    edge.update(overrides)
    return edge


def _semantic(**overrides):
    semantic = {
        "semantic_id": "semantic-a", "node_id": "node-a", "repository_id": "repo",
        "summary": "payment close flow",
        "business_terms": [{"term": "payment", "normalized_term": "payment", "match_type": "exact", "evidence_refs": ["ev-1"]}],
        "semantic_source": "ai_inferred", "evidence_refs": ["ev-1"], "status": "candidate",
    }
    semantic.update(overrides)
    return semantic


def _evidence(**overrides):
    evidence = {
        "evidence_id": "ev-1", "repository_id": "repo", "evidence_type": "source_range",
        "file_path": "src/payment.py", "start_line": 1, "end_line": 2,
        "source_revision": "commit-a", "extractor": "unit-test",
    }
    evidence.update(overrides)
    return evidence


def test_validate_node_accepts_all_six_kinds_with_minimal_payload():
    assert set(MINIMAL_PAYLOADS) == NODE_KINDS
    for kind, payload in MINIMAL_PAYLOADS.items():
        assert validate_node(_node(kind, payload), CONTEXT) is None


def test_validate_node_rejects_invalid_kind_missing_payload_and_unsigned_method():
    invalid_kind = _node("Behavior", MINIMAL_PAYLOADS["Behavior"])
    invalid_kind["kind"] = "Widget"
    with pytest.raises(ValidationError) as exc:
        validate_node(invalid_kind, CONTEXT)
    assert str(exc.value) == "invalid node kind"
    incomplete = {key: value for key, value in MINIMAL_PAYLOADS["Behavior"].items() if key != "return_type"}
    with pytest.raises(ValidationError, match="payload missing for Behavior"):
        validate_node(_node("Behavior", incomplete), CONTEXT)
    with pytest.raises(ValidationError, match="signature required for method node"):
        validate_node(_node("Behavior", MINIMAL_PAYLOADS["Behavior"], sub_kind="method"), CONTEXT)
    with pytest.raises(ValidationError, match="invalid node range"):
        validate_node(_node("Behavior", MINIMAL_PAYLOADS["Behavior"], start_line=5, end_line=2), CONTEXT)


def test_validate_edge_accepts_legal_pairs_and_enforces_common_fields():
    behavior_kinds = {"caller": "Behavior", "callee": "Behavior"}
    assert validate_edge(_edge(), CONTEXT, behavior_kinds) is None
    contract_pair = {"api": "Contract", "handler": "Behavior"}
    triggers = _edge(edge_id="edge-2", from_node_id="api", to_node_id="handler", edge_type="triggers")
    assert validate_edge(triggers, CONTEXT, contract_pair) is None
    required = ("edge_type", "semantics", "is_heuristic", "status", "stale", "evidence_level", "evidence_refs")
    for field in required:
        broken = _edge()
        broken.pop(field)
        with pytest.raises(ValidationError, match="missing edge fields"):
            validate_edge(broken, CONTEXT, behavior_kinds)
    for dropped in ("summary", "interaction_role", "impact"):
        semantics = {key: value for key, value in _edge()["semantics"].items() if key != dropped}
        with pytest.raises(ValidationError, match="edge semantics requires summary, interaction_role and impact"):
            validate_edge(_edge(semantics=semantics), CONTEXT, behavior_kinds)
    without_call_sites = _edge()
    without_call_sites.pop("call_sites")
    with pytest.raises(ValidationError, match="call_sites required for this edge type"):
        validate_edge(without_call_sites, CONTEXT, behavior_kinds)
    with pytest.raises(ValidationError, match="AI edge requires heuristic flag and evidence"):
        validate_edge(_edge(evidence_level="ai_inferred", is_heuristic=False), CONTEXT, behavior_kinds)
    with pytest.raises(ValidationError, match="AI edge requires heuristic flag and evidence"):
        validate_edge(_edge(evidence_level="ai_inferred", is_heuristic=True, evidence_refs=[]), CONTEXT, behavior_kinds)
    with pytest.raises(ValidationError, match="stale_reason required when edge is stale"):
        validate_edge(_edge(stale=True), CONTEXT, behavior_kinds)


def test_edge_matrix_blank_cell_denies_by_default():
    blank_cells = [
        (_edge(from_node_id="gateway"), {"gateway": "Integration", "callee": "Behavior"}),
        (_edge(from_node_id="state", to_node_id="row", edge_type="reads"), {"state": "State", "row": "Data"}),
        (_edge(from_node_id="row"), {"row": "Data", "callee": "Behavior"}),
    ]
    for edge, kinds in blank_cells:
        with pytest.raises(ValidationError) as exc:
            validate_edge(edge, CONTEXT, kinds)
        assert exc.value.code == "relation_matrix_violation"
    assert validate_edge(_edge(), CONTEXT, {"caller": "Behavior", "callee": "Behavior"}) is None


def test_validate_semantic_rejects_non_candidate_non_ai_source_and_malformed_business_terms():
    with pytest.raises(ValidationError, match="only ai_inferred candidate semantics are accepted"):
        validate_semantic(_semantic(status="accepted"), CONTEXT, {"node-a"})
    with pytest.raises(ValidationError, match="only ai_inferred candidate semantics are accepted"):
        validate_semantic(_semantic(semantic_source="static_analysis"), CONTEXT, {"node-a"})
    with pytest.raises(ValidationError, match="business_terms must be a non-empty array"):
        validate_semantic(_semantic(business_terms=[]), CONTEXT, {"node-a"})
    with pytest.raises(ValidationError, match="business_terms entries require term, normalized_term, match_type and evidence_refs"):
        validate_semantic(_semantic(business_terms=[{"term": "payment"}]), CONTEXT, {"node-a"})
    with pytest.raises(ValidationError) as exc:
        validate_semantic(_semantic(node_id="ghost"), CONTEXT, {"node-a"})
    assert exc.value.code == "not_found"


def _indexed_node(store, node_id):
    store.upsert("node", {
        "node_id": node_id, "repository_id": "repo", "kind": "Behavior", "name": node_id,
        "qualified_name": f"example.{node_id}", "file_path": f"{node_id}.java",
        "start_line": 1, "end_line": 2, "language": "java", "payload_json": {},
        "evidence_refs_json": [], "target_commit": "commit-a",
    })


def test_node_semantic_same_id_replay_is_idempotent_current_record(tmp_path):
    store = Store(str(tmp_path / "contracts.db"))
    try:
        _indexed_node(store, "node-a")
        record = {
            "semantic_id": "semantic-dup", "node_id": "node-a", "repository_id": "repo",
            "target_commit": "commit-a", "summary": "payment replay",
            "business_terms_json": [{"normalized_term": "payment", "concept_id": None}],
            "semantic_source": "ai_inferred", "evidence_refs_json": [], "status": "accepted",
        }
        store.atomic_semantics([dict(record)])
        store.atomic_semantics([dict(record)])
        count = store.db.execute(
            "SELECT COUNT(*) FROM node_semantic WHERE semantic_id=?", ("semantic-dup",)
        ).fetchone()[0]
        assert count == 1
        rebuilt = SemanticIndex(store).rebuild("repo", "commit-a")
        assert rebuilt["indexed_semantics"] == 1
        hits = [row["semantic_id"] for row in SemanticIndex(store).search("repo", "commit-a", "payment")]
        assert hits == ["semantic-dup"]
    finally:
        store.close()


def test_validate_evidence_rejects_missing_fields_bad_type_bad_range_and_hash_mismatch():
    for field in ("evidence_id", "repository_id", "evidence_type", "source_revision", "extractor"):
        broken = _evidence()
        broken.pop(field)
        with pytest.raises(ValidationError, match="missing evidence fields"):
            validate_evidence(broken, CONTEXT)
    with pytest.raises(ValidationError, match="invalid evidence_type"):
        validate_evidence(_evidence(evidence_type="wiki"), CONTEXT)
    for field, value in (("repository_id", "other-repo"), ("source_revision", "commit-b")):
        with pytest.raises(ValidationError) as exc:
            validate_evidence(_evidence(**{field: value}), CONTEXT)
        assert exc.value.code == "version_mismatch"
    for field in ("file_path", "start_line", "end_line"):
        broken = _evidence()
        broken.pop(field)
        with pytest.raises(ValidationError, match="evidence range fields required"):
            validate_evidence(broken, CONTEXT)
    with pytest.raises(ValidationError, match="call_site endpoint fields required"):
        validate_evidence(_evidence(evidence_type="call_site", from_node_id="a"), CONTEXT)
    complete_call_site = _evidence(evidence_type="call_site", from_node_id="a", to_node_id="b")
    assert validate_evidence(complete_call_site, CONTEXT) is None
    with pytest.raises(ValidationError, match="invalid evidence range"):
        validate_evidence(_evidence(start_line=9, end_line=3), CONTEXT)
    snippet = "return order.close();"
    digest = hashlib.sha256(snippet.encode()).hexdigest()
    assert validate_evidence(_evidence(snippet=snippet, snippet_hash=f"sha256:{digest}"), CONTEXT) is None
    with pytest.raises(ValidationError, match="snippet_hash mismatch"):
        validate_evidence(_evidence(snippet=snippet, snippet_hash="sha256:" + "0" * 64), CONTEXT)


def test_snapshot_state_machine_transition_table():
    validate_snapshot_transition(None, "staging")
    validate_snapshot_transition("staging", "published")
    validate_snapshot_transition("staging", "rejected")
    validate_snapshot_transition("published", "superseded")
    illegal_transitions = [
        ("superseded", "published"), ("superseded", "staging"),
        ("rejected", "staging"), ("rejected", "published"),
        ("published", "rejected"), ("published", "staging"),
        ("mystery", "published"),
    ]
    for previous, current in illegal_transitions:
        with pytest.raises(ValidationError) as exc:
            validate_snapshot_transition(previous, current)
        assert exc.value.code == "INVALID_STATE"
    with pytest.raises(ValidationError) as exc:
        validate_snapshot_transition("staging", "archived")
    assert exc.value.code == "INVALID_STATE"


def test_phase_fixture_transport_enabled_marks_phase_five_passed():
    assert phase_statuses(external_transport=True)[-1] == {
        "phase": 5, "status": "passed", "reason": None, "next_action": "publish",
    }
