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
    "SCHEMA_INVALID": False,
    "INVALID_STATE": False,
    "REQUEST_ID_REQUIRED": False,
    "UNSUPPORTED_SCHEMA_VERSION": False,
    "TOOL_VERSION_UNSUPPORTED": False,
    "REPOSITORY_NOT_FOUND": False,
    "REPOSITORY_CONTEXT_MISMATCH": False,
    "SNAPSHOT_CONTEXT_MISMATCH": False,
    "SCOPE_CONTEXT_MISMATCH": False,
    "EVIDENCE_NOT_FOUND": False,
    "EVIDENCE_HASH_MISMATCH": False,
    "EVIDENCE_LOCATION_INVALID": False,
    "CROSS_SNAPSHOT_REFERENCE": False,
    "OPERATION_NOT_FOUND": False,
    "OPERATION_PAYLOAD_CONFLICT": False,
    "PERMISSION_DENIED": False,
    "CHECKPOINT_NOT_RESUMABLE": False,
    "JOB_NOT_CANCELLABLE": False,
    "EXTERNAL_PUSH_FAILED": True,
    "RELEASE_GATE_FAILED": False,
    "QUERY_TRACE_NOT_FOUND": False,
    "TRACE_CONTEXT_MISMATCH": False,
    "SKILL_NAME_REQUIRED": False,
    "SKILL_NOT_FOUND": False,
    "SKILL_TRIGGER_NOT_FOUND": False,
    "SKILL_EVENT_NOT_FOUND": False,
    "SKILL_PERMISSION_REQUIRED": False,
    "SKILL_CONFIRMATION_REQUIRED": False,
    "BLACKBOX_UNPROVABLE_SKILL": False,
    "INVALID_ARGUMENT": False,
    "MAPPING_NOT_ACCEPTED": False,
    "KNOWLEDGE_NOT_FOUND": False,
    "KNOWLEDGE_COMMAND_NOT_CONFIGURED": False,
    "KNOWLEDGE_COMMAND_INVALID": False,
    "KNOWLEDGE_COMMAND_TIMEOUT": True,
    "KNOWLEDGE_COMMAND_FAILED": True,
    "GOLDEN_SET_NOT_FOUND": False,
    "EVALUATION_RUN_NOT_FOUND": False,
    "FORBIDDEN": False,
    "CREDENTIAL_PLAINTEXT_FORBIDDEN": False,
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
SYNC_TOOLS = ["ingest", "update", "detect_conflicts", "check_coverage", "publish", "job", "status"]
SYNC_TOOLS += ["stale_event", "evidence_verify", "push"]
SYNC_TOOLS += ["snapshot_catalog"]
SYNC_TOOLS += ["stale_event_read", "job_cancel", "job_resume"]
MODULE07_TOOLS = ["mining_discover", "mining_run", "knowledge_generate", "knowledge_confirm", "knowledge_reject", "knowledge_command_status", "evaluation_golden_set", "evaluation_run", "evaluation_get", "snapshot_switch", "snapshot_cleanup", "health", "index_rebuild", "export"]
SYNC_TOOLS += ["confirmation_audit"]
QUERY_ORCHESTRATION_TOOLS = ["query", "query_trace_read"]
SKILL_CONTROL_TOOLS = ["skill_trigger", "skill_status", "skill_events"]
CANONICAL_QUERY_TOOLS = [
    "get_nodes", "evidence_get", "code_context_get", "search_nodes", "get_edges",
    "traverse_graph", "find_paths", "analyze_impact",
]
CANONICAL_BUSINESS_TOOLS = [
    "list_scopes", "list_domains", "list_concepts", "list_contexts",
    "dict_write", "dict_read", "business_mapping_search", "business_mapping_get",
    "business_mapping_expand", "business_mapping_reverse", "business_mapping_confirm", "search_paths", "confirm", "confirmation_audit", "business_fts_rebuild",
]
CANONICAL_TOOLS = CODE_FACT_TOOLS + CANONICAL_QUERY_TOOLS + CANONICAL_BUSINESS_TOOLS + SYNC_TOOLS + QUERY_ORCHESTRATION_TOOLS + SKILL_CONTROL_TOOLS + MODULE07_TOOLS
IMPLEMENTED_CANONICAL_TOOLS = set(CANONICAL_TOOLS)
PLANNED_TOOLS = {"mapping_generate", "admin_export"}
COMPATIBILITY_ALIASES = {
    "get_nodes": "node_batch_get",
    "evidence_get": "evidence_batch_get",
}
TOOLS = CODE_FACT_TOOLS + BUSINESS_TOOLS + SYNC_TOOLS + QUERY_READ_TOOLS + QUERY_ANALYSIS_TOOLS + QUERY_ORCHESTRATION_TOOLS + SKILL_CONTROL_TOOLS
