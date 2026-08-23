from code_context_storage_mcp.entities import BusinessMappingRecord, BusinessMappingStepRecord, NodeRecord


def test_node_record_round_trips_json_fields():
    node = NodeRecord(
        node_id="n-1", repository_id="repo", target_commit="commit", kind="Behavior",
        name="run", qualified_name="C#run", file_path="src/C.java", start_line=1,
        end_line=2, language="java", payload={"declaring_type": "C", "parameter_types": [], "return_type": "void"},
        evidence_refs=("ev-1",), signature="void run()", sub_kind="method",
    )
    restored = NodeRecord.from_record(node.to_record())
    assert restored == node
    assert restored.evidence_refs == ("ev-1",)


def test_mapping_record_round_trips_ordered_steps():
    mapping = BusinessMappingRecord(
        mapping_id="m-1", repository_id="repo", target_commit="commit", biz_id="biz-1",
        scope_id="scope-1", domain_id="domain-1", concept_id="concept-1", context_id="context-1",
        document_type="flow", title="title", requirement="requirement", summary="summary",
        preconditions=(), trigger={}, state_changes=(), data_changes=(), side_effects=(), nodes=(),
        edges=(), evidence_refs=(), status="candidate", source="ai_inferred", created_at="now",
        updated_at="now", steps=(BusinessMappingStepRecord(step_id="step-1", order=1, node_ids=("n-1",), edge_ids=(), evidence_refs=(), source_read_refs=(), depends_on=()),),
    )
    assert BusinessMappingRecord.from_record(mapping.to_record()) == mapping
