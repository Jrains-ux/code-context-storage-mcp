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
GRAPH_DIRECTIONS = {"out", "in", "both"}
GRAPH_TRUNCATION_REASONS = {
    "node_budget_exceeded",
    "edge_budget_exceeded",
    "max_depth_reached",
    "stop_sub_kind_reached",
}
RESPONSE_STATUS_FIELDS = ("truncated", "truncation_reasons", "degraded", "degradation_reasons")
DOMAIN_ERROR_CODES = {
    "CONTEXT_REQUIRED": False,
    "SNAPSHOT_NOT_PUBLISHED": False,
    "SNAPSHOT_STALE": False,
    "TRAVERSAL_BUDGET_EXCEEDED": False,
    "ARTIFACT_CONFLICT": False,
    "EVIDENCE_REQUIRED": False,
    "CAS_VERSION_MISMATCH": True,
    "SEMANTIC_EXPANSION_INCOMPLETE": False,
    "IDEMPOTENCY_CONFLICT": False,
    "VERSION_MISMATCH": False,
    "CAS_CONFLICT": True,
    "UNKNOWN_TOOL": False,
}
CODE_FACT_TOOLS = [
    "code_facts_validate", "code_facts_commit", "edge_validate", "edge_batch_upsert",
    "node_semantic_validate", "node_semantic_batch_upsert", "semantic_confirm", "graph_context_get",
    "node_batch_get", "evidence_batch_get", "semantic_fts_rebuild",
]
BUSINESS_TOOLS = [
    "business_candidates_validate", "business_directory_batch_upsert",
    "business_contexts_batch_upsert", "business_mappings_validate",
    "business_mappings_batch_upsert", "business_coverage_record",
]
BUSINESS_DOCUMENT_TYPES = {"flow", "capability", "rule", "integration"}
BUSINESS_CANDIDATE_STATUS = "candidate"
BUSINESS_AI_SOURCE = "ai_inferred"
QUERY_READ_TOOLS = ["business_directory_get", "business_context_list", "business_mapping_list", "semantic_term_search"]
QUERY_ANALYSIS_TOOLS = ["search_nodes", "traverse_graph", "find_paths", "analyze_impact", "code_context_get"]
SYNC_TOOLS = ["update", "detect_conflicts", "check_coverage", "publish", "job", "status"]
CANONICAL_QUERY_TOOLS = [
    "get_nodes", "evidence_get", "code_context_get", "search_nodes", "get_edges",
    "traverse_graph", "find_paths", "analyze_impact",
]
CANONICAL_BUSINESS_TOOLS = ["business_mapping_search", "business_mapping_get", "business_mapping_expand", "business_mapping_reverse", "business_mapping_confirm"]
CANONICAL_TOOLS = CODE_FACT_TOOLS + CANONICAL_QUERY_TOOLS + CANONICAL_BUSINESS_TOOLS + SYNC_TOOLS
IMPLEMENTED_CANONICAL_TOOLS = set(CANONICAL_TOOLS)
PLANNED_TOOLS = {"ingest", "push", "evidence_verify", "dict_read", "dict_write", "mapping_generate", "admin_export"}
COMPATIBILITY_ALIASES = {
    "get_nodes": "node_batch_get",
    "evidence_get": "evidence_batch_get",
}
TOOLS = CODE_FACT_TOOLS + BUSINESS_TOOLS + SYNC_TOOLS + QUERY_READ_TOOLS + QUERY_ANALYSIS_TOOLS
