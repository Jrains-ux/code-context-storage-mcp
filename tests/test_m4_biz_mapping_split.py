import pytest
from code_context_storage_mcp.validators import ValidationError, validate_business_mapping
from code_context_storage_mcp.entities import BusinessMappingRecord
from code_context_storage_mcp.server import handle
from code_context_storage_mcp.store import Store


def _base_payload():
    context = {"repository_id": "r", "target_commit": "c"}
    evidence = {"evidence_id": "ev", "repository_id": "r", "evidence_type": "source_range",
                "file_path": "A.java", "start_line": 1, "end_line": 2, "source_revision": "c", "extractor": "test"}
    node = {"node_id": "n", "repository_id": "r", "kind": "Behavior", "sub_kind": "method",
            "name": "run", "qualified_name": "A#run", "signature": "void run()",
            "file_path": "A.java", "start_line": 1, "end_line": 2, "language": "java",
            "payload": {"declaring_type": "A", "parameter_types": [], "return_type": "void"},
            "evidence_refs": ["ev"], "target_commit": "c"}
    edge = {"edge_id": "e", "repository_id": "r", "from_node_id": "n", "to_node_id": "n",
            "edge_type": "calls", "call_sites": [{"file_path": "A.java", "start_line": 1, "end_line": 1}],
            "semantics": {"summary": "calls", "interaction_role": "call", "impact": "continues"},
            "evidence_level": "ai_inferred", "is_heuristic": True, "evidence_refs": ["ev"],
            "status": "active", "stale": False, "target_commit": "c"}
    common = {"repository_id": "r", "target_commit": "c", "status": "candidate",
              "source": "ai_inferred", "evidence_refs": ["ev"]}
    directory = {
        "scopes": [{**common, "scope_id": "s", "name": "S", "summary": "S"}],
        "domains": [{**common, "domain_id": "d", "scope_id": "s", "name": "D", "summary": "D"}],
        "concepts": [{**common, "concept_id": "p", "domain_id": "d", "name": "P",
                      "normalized_name": "p", "summary": "P"}],
    }
    contexts = [{**common, "context_id": "x", "concept_id": "p", "name": "X",
                 "summary": "X", "trigger_node_ids": ["n"]}]
    return context, evidence, node, edge, common, directory, contexts


def _make_mapping(common, steps, nodes=None, edges=None, extra=None):
    m = {**common, "mapping_id": "m", "biz_id": "b", "scope_id": "s", "domain_id": "d",
         "concept_id": "p", "context_id": "x", "document_type": "flow", "title": "T",
         "requirement": "R", "summary": "M", "preconditions": [], "trigger": {},
         "state_changes": [], "data_changes": [], "side_effects": [],
         "evidence_refs": ["ev"], "confidence": 0.8, "confirmed_by": None,
         "created_at": "2026-08-22T00:00:00Z", "updated_at": "2026-08-22T00:00:00Z",
         "stale_reason": None, "steps": steps}
    if nodes is not None:
        m["nodes"] = nodes
    else:
        m["nodes"] = [{"node_id": "n", "step_ids": [s["step_id"] for s in steps]}]
    if edges is not None:
        m["edges"] = edges
    else:
        m["edges"] = [{"edge_id": "e", "step_ids": [s["step_id"] for s in steps]}]
    if extra:
        m.update(extra)
    return m


def _store_with_env(tmp_path, mapping_status="candidate"):
    store = Store(str(tmp_path / "db.sqlite"))
    context, evidence, node, edge, common, directory, contexts = _base_payload()
    handle(store, "code_facts_commit", {"context": context, "nodes": [node], "evidence": [evidence]})
    handle(store, "edge_batch_upsert", {"context": context, "edges": [edge]})
    handle(store, "business_directory_batch_upsert", {"context": context, **directory})
    handle(store, "business_contexts_batch_upsert", {"context": context, "contexts": contexts})
    steps = [{"step_id": "s1", "order": 1, "step_type": "action", "summary": "Step 1",
               "node_ids": ["n"], "edge_ids": ["e"], "depends_on": [],
               "evidence_refs": ["ev"], "source_read_refs": ["r1"]}]
    mapping = _make_mapping(common, steps, extra={"status": mapping_status})
    handle(store, "business_mappings_batch_upsert", {"context": context, "mappings": [mapping]})
    return store, context, common


# ─── C43: steps depends_on references existing step ───

class TestStepsDependsOn:
    def test_valid_depends_on_passes(self, tmp_path):
        store, context, common = _store_with_env(tmp_path)
        steps = [
            {"step_id": "s1", "order": 1, "step_type": "action", "summary": "Step 1",
             "node_ids": ["n"], "edge_ids": ["e"], "depends_on": [],
             "evidence_refs": ["ev"], "source_read_refs": ["r1"]},
            {"step_id": "s2", "order": 2, "step_type": "action", "summary": "Step 2",
             "node_ids": ["n"], "edge_ids": ["e"], "depends_on": ["s1"],
             "evidence_refs": ["ev"], "source_read_refs": ["r1"]},
        ]
        mapping = _make_mapping(common, steps)
        ctx_q = {"repository_id": "r", "target_commit": "c"}
        validate_business_mapping(mapping, context, store.business_directory(ctx_q),
                                  store.business_contexts(ctx_q), {"n"}, {"e"}, {"ev"})

    def test_invalid_depends_on_rejected(self, tmp_path):
        store, context, common = _store_with_env(tmp_path)
        steps = [
            {"step_id": "s1", "order": 1, "step_type": "action", "summary": "Step 1",
             "node_ids": ["n"], "edge_ids": ["e"], "depends_on": [],
             "evidence_refs": ["ev"], "source_read_refs": ["r1"]},
            {"step_id": "s2", "order": 2, "step_type": "action", "summary": "Step 2",
             "node_ids": ["n"], "edge_ids": ["e"], "depends_on": ["nonexistent"],
             "evidence_refs": ["ev"], "source_read_refs": ["r1"]},
        ]
        mapping = _make_mapping(common, steps)
        ctx_q = {"repository_id": "r", "target_commit": "c"}
        with pytest.raises(ValidationError, match="dependency"):
            validate_business_mapping(mapping, context, store.business_directory(ctx_q),
                                      store.business_contexts(ctx_q), {"n"}, {"e"}, {"ev"})


# ─── C44: steps impact subfields round_trip ───

class TestStepsImpactSubfields:
    def test_impact_subfields_round_trip(self, tmp_path):
        store, context, common = _store_with_env(tmp_path)
        steps = [
            {"step_id": "s1", "order": 1, "step_type": "action", "summary": "Step 1",
             "node_ids": ["n"], "edge_ids": ["e"], "depends_on": [],
             "evidence_refs": ["ev"], "source_read_refs": ["r1"],
             "preconditions": [{"type": "precond", "evidence_refs": ["ev"]}],
             "state_changes": [{"field": "status", "evidence_refs": ["ev"]}],
             "data_changes": [{"table": "orders", "evidence_refs": ["ev"]}],
             "side_effects": [{"type": "log", "evidence_refs": ["ev"]}]},
        ]
        mapping = _make_mapping(common, steps)
        ctx_q = {"repository_id": "r", "target_commit": "c"}
        validate_business_mapping(mapping, context, store.business_directory(ctx_q),
                                  store.business_contexts(ctx_q), {"n"}, {"e"}, {"ev"})
        record = BusinessMappingRecord.from_record({**mapping})
        step_rec = record.steps[0]
        assert len(step_rec.preconditions) == 1
        assert len(step_rec.state_changes) == 1
        assert len(step_rec.data_changes) == 1
        assert len(step_rec.side_effects) == 1
        back = step_rec.to_record()
        assert len(back["preconditions"]) == 1
        assert len(back["state_changes"]) == 1


# ─── C45: trigger_type six enumerations ───

class TestTriggerTypeEnumerations:
    VALID_TYPES = ["http", "message", "event", "schedule", "internal_call", "manual"]

    def test_each_valid_trigger_type_passes(self, tmp_path):
        store, context, common = _store_with_env(tmp_path)
        ctx_q = {"repository_id": "r", "target_commit": "c"}
        for ttype in self.VALID_TYPES:
            steps = [{"step_id": "s1", "order": 1, "step_type": "trigger", "summary": "Step 1",
                       "node_ids": ["n"], "edge_ids": ["e"], "depends_on": [],
                       "evidence_refs": ["ev"], "source_read_refs": ["r1"]}]
            mapping = _make_mapping(common, steps, extra={"trigger": {"trigger_type": ttype, "source": "test"}})
            validate_business_mapping(mapping, context, store.business_directory(ctx_q),
                                      store.business_contexts(ctx_q), {"n"}, {"e"}, {"ev"})
            record = BusinessMappingRecord.from_record({**mapping})
            assert record.trigger["trigger_type"] == ttype


# ─── C46: trigger rejects invalid type ───
# Design-implementation difference: validators.py requires trigger to be a dict
# but does NOT validate trigger_type field existence or enum value.

class TestTriggerRejectsInvalid:
    def test_invalid_trigger_type_not_validated(self, tmp_path):
        store, context, common = _store_with_env(tmp_path)
        ctx_q = {"repository_id": "r", "target_commit": "c"}
        steps = [{"step_id": "s1", "order": 1, "step_type": "trigger", "summary": "Step 1",
                   "node_ids": ["n"], "edge_ids": ["e"], "depends_on": [],
                   "evidence_refs": ["ev"], "source_read_refs": ["r1"]}]
        mapping = _make_mapping(common, steps, extra={"trigger": {"trigger_type": "invalid_type"}})
        validate_business_mapping(mapping, context, store.business_directory(ctx_q),
                                  store.business_contexts(ctx_q), {"n"}, {"e"}, {"ev"})
        # KNOWN DIFFERENCE: Design requires trigger_type enum validation,
        # but current implementation only checks trigger is a dict.


# ─── C47: related_mappings object structure ───
# Design-implementation difference: validators.py uses _require_string_list,
# but design requires object array. Current stores as tuple[str, ...].

class TestRelatedMappingsStructure:
    def test_mapping_level_related_mappings_string_list(self, tmp_path):
        store, context, common = _store_with_env(tmp_path)
        ctx_q = {"repository_id": "r", "target_commit": "c"}
        steps = [{"step_id": "s1", "order": 1, "step_type": "action", "summary": "Step 1",
                   "node_ids": ["n"], "edge_ids": ["e"], "depends_on": [],
                   "evidence_refs": ["ev"], "source_read_refs": ["r1"]}]
        mapping = _make_mapping(common, steps, extra={"related_mappings": ["m2", "m3"]})
        validate_business_mapping(mapping, context, store.business_directory(ctx_q),
                                  store.business_contexts(ctx_q), {"n"}, {"e"}, {"ev"})
        # Note: BusinessMappingRecord does not have related_mappings field,
        # it only exists on steps. The mapping-level related_mappings is validated
        # but not round-tripped through the record entity.
        # KNOWN DIFFERENCE: Design requires object structure, current is string list.

    def test_step_level_related_mappings_string_list(self, tmp_path):
        store, context, common = _store_with_env(tmp_path)
        ctx_q = {"repository_id": "r", "target_commit": "c"}
        steps = [{"step_id": "s1", "order": 1, "step_type": "action", "summary": "Step 1",
                   "node_ids": ["n"], "edge_ids": ["e"], "depends_on": [],
                   "evidence_refs": ["ev"], "source_read_refs": ["r1"],
                   "related_mappings": ["m2"]}]
        mapping = _make_mapping(common, steps)
        validate_business_mapping(mapping, context, store.business_directory(ctx_q),
                                  store.business_contexts(ctx_q), {"n"}, {"e"}, {"ev"})
        record = BusinessMappingRecord.from_record({**mapping})
        step_rm = record.steps[0].to_record().get("related_mappings", ())
        assert isinstance(step_rm, tuple) or isinstance(step_rm, list)


# ─── C48: flow type requires steps ───

class TestFlowTypeConstraints:
    def test_flow_requires_steps(self, tmp_path):
        store, context, common = _store_with_env(tmp_path)
        ctx_q = {"repository_id": "r", "target_commit": "c"}
        mapping = _make_mapping(common, [], extra={"document_type": "flow"})
        with pytest.raises(ValidationError, match="steps"):
            validate_business_mapping(mapping, context, store.business_directory(ctx_q),
                                      store.business_contexts(ctx_q), {"n"}, {"e"}, {"ev"})

    def test_flow_with_empty_trigger_passes(self, tmp_path):
        store, context, common = _store_with_env(tmp_path)
        ctx_q = {"repository_id": "r", "target_commit": "c"}
        steps = [{"step_id": "s1", "order": 1, "step_type": "action", "summary": "Step 1",
                   "node_ids": ["n"], "edge_ids": ["e"], "depends_on": [],
                   "evidence_refs": ["ev"], "source_read_refs": ["r1"]}]
        mapping = _make_mapping(common, steps, extra={"document_type": "flow", "trigger": {}})
        validate_business_mapping(mapping, context, store.business_directory(ctx_q),
                                  store.business_contexts(ctx_q), {"n"}, {"e"}, {"ev"})


# ─── C49: capability/rule/integration type constraints ───

class TestDocumentTypeVariants:
    def test_capability_without_trigger_valid(self, tmp_path):
        store, context, common = _store_with_env(tmp_path)
        ctx_q = {"repository_id": "r", "target_commit": "c"}
        steps = [{"step_id": "s1", "order": 1, "step_type": "action", "summary": "Step 1",
                   "node_ids": ["n"], "edge_ids": ["e"], "depends_on": [],
                   "evidence_refs": ["ev"], "source_read_refs": ["r1"],
                   "preconditions": [{"type": "check", "evidence_refs": ["ev"]}]}]
        mapping = _make_mapping(common, steps, extra={
            "document_type": "capability", "trigger": {},
            "preconditions": [{"type": "check", "evidence_refs": ["ev"]}]
        })
        validate_business_mapping(mapping, context, store.business_directory(ctx_q),
                                  store.business_contexts(ctx_q), {"n"}, {"e"}, {"ev"})

    def test_rule_type_valid(self, tmp_path):
        store, context, common = _store_with_env(tmp_path)
        ctx_q = {"repository_id": "r", "target_commit": "c"}
        steps = [{"step_id": "s1", "order": 1, "step_type": "action", "summary": "Step 1",
                   "node_ids": ["n"], "edge_ids": ["e"], "depends_on": [],
                   "evidence_refs": ["ev"], "source_read_refs": ["r1"]}]
        mapping = _make_mapping(common, steps, extra={
            "document_type": "rule", "state_changes": [], "side_effects": []
        })
        validate_business_mapping(mapping, context, store.business_directory(ctx_q),
                                  store.business_contexts(ctx_q), {"n"}, {"e"}, {"ev"})

    def test_integration_type_valid(self, tmp_path):
        store, context, common = _store_with_env(tmp_path)
        ctx_q = {"repository_id": "r", "target_commit": "c"}
        steps = [{"step_id": "s1", "order": 1, "step_type": "integration", "summary": "Step 1",
                   "node_ids": ["n"], "edge_ids": ["e"], "depends_on": [],
                   "evidence_refs": ["ev"], "source_read_refs": ["r1"]}]
        mapping = _make_mapping(common, steps, extra={"document_type": "integration"})
        validate_business_mapping(mapping, context, store.business_directory(ctx_q),
                                  store.business_contexts(ctx_q), {"n"}, {"e"}, {"ev"})
