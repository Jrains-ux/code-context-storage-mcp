NODE_KINDS = {"Contract", "Trigger", "Behavior", "Data", "State", "Integration"}
PAYLOAD_REQUIRED = {
    "Contract": {"contract_kind", "protocol", "operation"},
    "Trigger": {"trigger_kind"},
    "Behavior": {"declaring_type", "parameter_types", "return_type"},
    "Data": {"data_kind"},
    "State": {"state_kind", "values"},
    "Integration": {"integration_kind", "protocol"},
}
EDGE_MATRIX = {
    ("Contract", "Behavior"): {"triggers"},
    ("Trigger", "Behavior"): {"consumes"},
    ("Behavior", "Contract"): {"intercepts"},
    ("Behavior", "Behavior"): {"calls", "dispatches", "implements", "overrides", "registers"},
    ("Behavior", "Data"): {"reads", "writes", "transforms"},
    ("Behavior", "State"): {"uses"},
    ("Behavior", "Integration"): {"calls_external", "publishes"},
    ("Data", "Data"): {"relates", "composes"},
    ("Data", "State"): {"typed_as"},
    ("State", "State"): {"contains"},
}
TOOLS = [
    "code_facts_validate", "code_facts_commit", "edge_validate", "edge_batch_upsert",
    "node_semantic_validate", "node_semantic_batch_upsert", "graph_context_get",
    "node_batch_get", "evidence_batch_get", "semantic_fts_rebuild",
]
