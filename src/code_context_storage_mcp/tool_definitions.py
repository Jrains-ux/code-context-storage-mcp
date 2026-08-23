from .contracts import CANONICAL_TOOLS, IMPLEMENTED_CANONICAL_TOOLS, PLANNED_TOOLS, TOOLS


def _context_properties():
    return {"context": {"type": "object", "required": ["repository_id", "target_commit"]}}


def _definition(name, required, properties):
    return {"name": name, "description": name.replace("_", " "), "inputSchema": {"type": "object", "required": required, "properties": properties}}


TOOL_DEFINITIONS = {}
for _name in dict.fromkeys(TOOLS + CANONICAL_TOOLS):
    if _name in {"code_facts_validate", "code_facts_commit"}:
        _props = _context_properties() | {"nodes": {"type": "array", "items": {"type": "object"}}, "evidence": {"type": "array", "items": {"type": "object"}}, "idempotency_key": {"type": "string"}}
        _required = ["context"]
    elif _name in {"edge_validate", "edge_batch_upsert"}:
        _props = _context_properties() | {"edges": {"type": "array", "items": {"type": "object"}}, "idempotency_key": {"type": "string"}}
        _required = ["context", "edges"]
    elif _name in {"node_semantic_validate", "node_semantic_batch_upsert"}:
        _props = _context_properties() | {"semantics": {"type": "array", "items": {"type": "object"}}, "idempotency_key": {"type": "string"}}
        _required = ["context", "semantics"]
    elif _name == "semantic_confirm":
        _props = _context_properties() | {"semantic_id": {"type": "string"}, "confirmed_by": {"type": "string"}, "expected_version": {"type": "integer", "minimum": 1}}
        _required = ["context", "semantic_id", "confirmed_by", "expected_version"]
    elif _name == "graph_context_get":
        _props = {
            "repository_id": {"type": "string"}, "target_commit": {"type": "string"},
            "start_node_ids": {"type": "array", "minItems": 1, "items": {"type": "string"}},
            "direction": {"enum": ["out", "in", "both"]},
            "depth": {"type": "integer", "minimum": 0, "maximum": 10},
            "edge_types": {"type": "array", "items": {"type": "string"}},
            "node_budget": {"type": "integer", "minimum": 1, "maximum": 1000},
            "edge_budget": {"type": "integer", "minimum": 1, "maximum": 2000},
            "stop_sub_kinds": {"type": "array", "items": {"type": "string"}},
            "include": {"type": "array", "items": {"enum": ["node_semantics", "evidence"]}},
            "snapshot_id": {"type": "string"},
        }
        _required = ["repository_id", "target_commit", "start_node_ids"]
    elif _name == "search_nodes":
        _props = {"repository_id": {"type": "string"}, "target_commit": {"type": "string"}, "terms": {"type": "array", "minItems": 1, "items": {"type": "string"}}, "limit": {"type": "integer", "minimum": 1, "maximum": 100}, "snapshot_id": {"type": "string"}}
        _required = ["repository_id", "target_commit", "terms"]
    elif _name == "get_edges":
        _props = {"repository_id": {"type": "string"}, "target_commit": {"type": "string"}, "edge_ids": {"type": "array", "items": {"type": "string"}}, "from_node_ids": {"type": "array", "items": {"type": "string"}}, "to_node_ids": {"type": "array", "items": {"type": "string"}}, "edge_types": {"type": "array", "items": {"type": "string"}}, "snapshot_id": {"type": "string"}}
        _required = ["repository_id", "target_commit"]
    elif _name in {"find_paths", "analyze_impact", "traverse_graph"}:
        _props = {"repository_id": {"type": "string"}, "target_commit": {"type": "string"}, "start_node_ids": {"type": "array", "minItems": 1, "items": {"type": "string"}}, "from_node_id": {"type": "string"}, "to_node_id": {"type": "string"}, "node_id": {"type": "string"}, "direction": {"enum": ["out", "in", "both"]}, "depth": {"type": "integer", "minimum": 0, "maximum": 10}, "node_budget": {"type": "integer", "minimum": 1, "maximum": 1000}, "edge_budget": {"type": "integer", "minimum": 1, "maximum": 2000}, "edge_types": {"type": "array", "items": {"type": "string"}}, "snapshot_id": {"type": "string"}}
        _required = ["repository_id", "target_commit"] + (["from_node_id", "to_node_id"] if _name == "find_paths" else (["node_id"] if _name == "analyze_impact" else ["start_node_ids"]))
    elif _name == "evidence_get":
        _props = {"repository_id": {"type": "string"}, "target_commit": {"type": "string"}, "evidence_ids": {"type": "array", "minItems": 1, "items": {"type": "string"}}, "include_snippet": {"type": "boolean"}, "snapshot_id": {"type": "string"}}
        _required = ["repository_id", "target_commit", "evidence_ids"]
    elif _name in {"business_mapping_search", "business_mapping_get", "business_mapping_expand", "business_mapping_reverse", "business_mapping_confirm"}:
        _props = {"repository_id": {"type": "string"}, "target_commit": {"type": "string"}, "context_id": {"type": "string"}, "mapping_id": {"type": "string"}, "mapping_ids": {"type": "array", "items": {"type": "string"}}, "node_id": {"type": "string"}, "edge_id": {"type": "string"}, "statuses": {"type": "array", "items": {"enum": ["candidate", "accepted", "rejected", "stale"]}}, "accepted_only": {"type": "boolean"}, "include_candidates": {"type": "boolean"}, "max_steps": {"type": "integer", "minimum": 1, "maximum": 1000}, "status": {"enum": ["accepted", "rejected", "stale"]}, "expected_version": {"type": "integer", "minimum": 1}, "actor": {"type": "string"}, "evidence_refs": {"type": "array", "minItems": 1, "items": {"type": "string"}}, "reason": {"type": "string"}, "snapshot_id": {"type": "string"}}
        _required = ["repository_id", "target_commit"]
        if _name in {"business_mapping_get", "business_mapping_expand"}: _required.append("mapping_id")
        if _name == "business_mapping_confirm": _required += ["mapping_id", "expected_version", "status", "actor", "evidence_refs"]
    elif _name == "node_batch_get":
        _props = {"repository_id": {"type": "string"}, "target_commit": {"type": "string"}, "node_ids": {"type": "array", "items": {"type": "string"}}, "file_path": {"type": "string"}, "snapshot_id": {"type": "string"}}
        _required = ["repository_id", "target_commit", "node_ids"]
    elif _name == "semantic_fts_rebuild":
        _props = {"repository_id": {"type": "string"}, "target_commit": {"type": "string"}, "include_statuses": {"type": "array", "items": {"enum": ["candidate", "accepted"]}}}
        _required = ["repository_id", "target_commit"]
    elif _name == "business_candidates_validate":
        _props = _context_properties() | {"candidates": {"type": "array", "items": {"type": "object"}}}
        _required = ["context", "candidates"]
    elif _name == "business_directory_batch_upsert":
        _props = _context_properties() | {"scopes": {"type": "array"}, "domains": {"type": "array"}, "concepts": {"type": "array"}, "idempotency_key": {"type": "string"}}
        _required = ["context", "scopes", "domains", "concepts"]
    elif _name == "business_contexts_batch_upsert":
        _props = _context_properties() | {"contexts": {"type": "array"}, "idempotency_key": {"type": "string"}}
        _required = ["context", "contexts"]
    elif _name in {"business_mappings_validate", "business_mappings_batch_upsert"}:
        _props = _context_properties() | {"mappings": {"type": "array"}, "idempotency_key": {"type": "string"}}
        _required = ["context", "mappings"]
    elif _name == "business_coverage_record":
        _props = _context_properties() | {"coverage": {"type": "object"}, "idempotency_key": {"type": "string"}}
        _required = ["context", "coverage"]
    elif _name == "business_directory_get":
        _props = {"repository_id": {"type": "string"}, "target_commit": {"type": "string"}, "scope_id": {"type": "string"}, "domain_id": {"type": "string"}, "concept_id": {"type": "string"}, "snapshot_id": {"type": "string"}}
        _required = ["repository_id", "target_commit"]
    elif _name == "business_context_list":
        _props = {"repository_id": {"type": "string"}, "target_commit": {"type": "string"}, "scope_id": {"type": "string"}, "domain_id": {"type": "string"}, "concept_id": {"type": "string"}, "snapshot_id": {"type": "string"}}
        _required = ["repository_id", "target_commit"]
    elif _name == "business_mapping_list":
        _props = {"repository_id": {"type": "string"}, "target_commit": {"type": "string"}, "context_id": {"type": "string"}, "mapping_ids": {"type": "array", "items": {"type": "string"}}, "document_type": {"type": "string"}, "include_candidates": {"type": "boolean", "default": False}, "snapshot_id": {"type": "string"}}
        _required = ["repository_id", "target_commit", "context_id"]
    elif _name == "semantic_term_search":
        _props = {"repository_id": {"type": "string"}, "target_commit": {"type": "string"}, "terms": {"type": "array", "items": {"type": "string"}}, "concept_id": {"type": "string"}, "node_ids": {"type": "array", "items": {"type": "string"}}, "include_statuses": {"type": "array", "items": {"enum": ["candidate", "accepted"]}}, "limit": {"type": "integer", "minimum": 1, "maximum": 100}, "snapshot_id": {"type": "string"}}
        _required = ["repository_id", "target_commit", "terms"]
    elif _name == "search_nodes":
        _props = {"repository_id": {"type": "string"}, "target_commit": {"type": "string"}, "query_text": {"type": "string", "minLength": 1}, "terms": {"type": "array", "items": {"type": "string"}}, "business_context": {"type": "object"}, "entry_rules": {"type": "array", "items": {"type": "object"}}, "filters": {"type": "object"}, "limit": {"type": "integer", "minimum": 1, "maximum": 100}, "execution_context": {"type": "object"}}
        _required = ["repository_id", "target_commit"]
    elif _name in {"traverse_graph", "find_paths", "analyze_impact", "code_context_get"}:
        _props = {"repository_id": {"type": "string"}, "target_commit": {"type": "string"}, "execution_context": {"type": "object"}, "traversal_policy": {"type": "object"}, "start_node_ids": {"type": "array", "items": {"type": "string"}}, "target_node_ids": {"type": "array", "items": {"type": "string"}}, "node_ids": {"type": "array", "items": {"type": "string"}}, "direction": {"enum": ["out", "in", "both"]}, "max_paths": {"type": "integer", "minimum": 1, "maximum": 100}}
        _required = ["repository_id", "target_commit"]
    elif _name == "update":
        _props = _context_properties() | {"operation_id": {"type": "string"}, "baseline_commit": {"type": "string"}, "target_commit": {"type": "string"}, "changes": {"type": "array", "items": {"type": "object"}}, "scope": {"type": "object"}, "config_version": {"type": "string"}, "idempotency_key": {"type": "string"}}
        _required = ["context", "operation_id", "baseline_commit", "target_commit", "changes", "scope", "config_version"]
    elif _name in {"detect_conflicts", "check_coverage", "publish", "job"}:
        _props = _context_properties() | {"operation_id": {"type": "string"}, "run_id": {"type": "string"}, "manifest_id": {"type": "string"}, "manifest": {"type": "object"}, "items": {"type": "array", "items": {"type": "object"}}, "threshold": {"type": "number", "minimum": 0, "maximum": 1}, "expected_parent_snapshot_id": {"type": ["string", "null"]}, "action": {"enum": ["retry", "cancel"]}, "idempotency_key": {"type": "string"}}
        _required = ["context", "operation_id"] + (["run_id", "manifest_id"] if _name == "publish" else [])
    elif _name in {"snapshot_list", "snapshot_switch", "snapshot_delete", "stale_mapping_cleanup", "health_check", "export_json", "export_csv"}:
        _props = {"repository_id": {"type": "string"}, "snapshot_id": {"type": "string"}, "target_commit": {"type": "string"}}
        _required = []
    elif _name == "status":
        _props = _context_properties() | {"operation_id": {"type": "string"}}
        _required = ["context"]
    else:
        _props = {"repository_id": {"type": "string"}, "target_commit": {"type": "string"}, "evidence_ids": {"type": "array", "items": {"type": "string"}}, "include_snippet": {"type": "boolean"}, "snapshot_id": {"type": "string"}}
        _required = ["repository_id", "target_commit", "evidence_ids"]
    TOOL_DEFINITIONS[_name] = _definition(_name, _required, _props)

# Catalog metadata is deliberately broader than the registered MCP set. Planned
# capabilities remain visible to review tooling without being callable.
TOOL_CATALOG = {
    name: {"canonical_name": name, "aliases": [], "status": "implemented" if name in IMPLEMENTED_CANONICAL_TOOLS else "planned"}
    for name in IMPLEMENTED_CANONICAL_TOOLS | PLANNED_TOOLS
}
for alias, canonical in {"get_nodes": "node_batch_get", "evidence_get": "evidence_batch_get", "code_context_get": "graph_context_get"}.items():
    TOOL_CATALOG.setdefault(canonical, {"canonical_name": canonical, "aliases": [], "status": "implemented"})["aliases"].append(alias)
