import hashlib, json, re
from .contracts import NODE_KINDS, PAYLOAD_REQUIRED, EDGE_MATRIX, BUSINESS_DOCUMENT_TYPES, BUSINESS_CANDIDATE_STATUS, BUSINESS_AI_SOURCE

SENSITIVE_PAYLOAD_KEY = re.compile(r"(?:^|[_-])(?:key|secret|token|credential|password)(?:$|[_-])", re.IGNORECASE)
CONFIG_REFERENCE = re.compile(r"\A[A-Za-z0-9_.:/\-#]+#[A-Za-z0-9_.:/\-#]+\Z")

def _validate_integration_payload(payload):
    for key, value in payload.items():
        if value is None or "." in key:
            continue
        if SENSITIVE_PAYLOAD_KEY.search(key) or key.endswith("_config_ref"):
            if not isinstance(value, str) or not CONFIG_REFERENCE.match(value):
                raise ValidationError(
                    f"Integration payload field {key} must reference controlled config instead of plaintext credentials",
                    "CREDENTIAL_PLAINTEXT_FORBIDDEN",
                    {"field": key},
                )

BUSINESS_CONCEPT_TYPES = BUSINESS_DOCUMENT_TYPES
BUSINESS_MAPPING_STEP_TYPES = {"trigger", "decision", "action", "state_change", "data_change", "integration", "side_effect"}

class ValidationError(ValueError):
    def __init__(self, message, code="validation_error", details=None, retryable=False):
        super().__init__(message); self.code=code; self.details=details or {}; self.retryable=retryable

def validate_traversal_policy(value: dict | None) -> dict:
    value = value or {}
    if not isinstance(value, dict): raise ValidationError("traversal_policy must be an object", "invalid_traversal_policy")
    result = {"direction": value.get("direction", "out"), "max_depth": value.get("max_depth", value.get("depth", 1)), "max_nodes": value.get("max_nodes", value.get("node_budget", 100)), "max_edges": value.get("max_edges", value.get("edge_budget", 200)), "allowed_edge_types": value.get("allowed_edge_types", value.get("edge_types")), "stop_node_kinds": value.get("stop_node_kinds", value.get("stop_sub_kinds", []))}
    if result["direction"] not in {"out", "in", "both"}: raise ValidationError("direction must be out, in, or both", "invalid_direction")
    for key, low, high in (("max_depth", 0, 10), ("max_nodes", 1, 1000), ("max_edges", 1, 2000)):
        if not isinstance(result[key], int) or isinstance(result[key], bool) or not low <= result[key] <= high: raise ValidationError(f"{key} is outside its allowed range", "invalid_traversal_policy")
    if result["allowed_edge_types"] is not None and (not isinstance(result["allowed_edge_types"], list) or not result["allowed_edge_types"] or any(not isinstance(x, str) or not x for x in result["allowed_edge_types"])): raise ValidationError("allowed_edge_types must be non-empty", "invalid_traversal_policy")
    if not isinstance(result["stop_node_kinds"], list) or any(not isinstance(x, str) or not x for x in result["stop_node_kinds"]): raise ValidationError("stop_node_kinds must be an array of strings", "invalid_traversal_policy")
    return result

ANALYSIS_RUN_STATUSES = {"pending", "running", "completed", "failed", "cancelled"}
SNAPSHOT_STATUSES = {"staging", "published", "superseded", "rejected"}
ARTIFACT_STATUSES = {"pending", "completed", "failed", "unresolved"}
EVIDENCE_TYPES = {"source_range", "call_site", "config_range", "doc_range"}

def validate_analysis_run_status(status):
    if status not in ANALYSIS_RUN_STATUSES:
        raise ValidationError("invalid analysis run status", "INVALID_STATE", {"status": status})

def validate_snapshot_transition(previous, current):
    if current not in SNAPSHOT_STATUSES:
        raise ValidationError("invalid snapshot status", "INVALID_STATE", {"status": current})
    allowed = {None: {"staging"}, "staging": {"published", "rejected"}, "published": {"superseded"}, "superseded": set(), "rejected": set()}
    if current not in allowed.get(previous, set()):
        raise ValidationError("invalid snapshot state transition", "INVALID_STATE", {"from": previous, "to": current})

def validate_artifact_item(item, target_commit):
    required = ("artifact_id", "artifact_type", "object_id", "status", "source_revision")
    missing = [key for key in required if not item.get(key)]
    if missing: raise ValidationError("missing artifact fields: " + ", ".join(missing))
    if item["status"] not in ARTIFACT_STATUSES: raise ValidationError("invalid artifact status", "INVALID_STATE")
    if item["source_revision"] != target_commit: raise ValidationError("artifact source revision mismatch", "version_mismatch")
    if item["status"] == "failed" and not item.get("error"): raise ValidationError("failed artifact requires error")

def context(ctx, keys=("repository_id", "target_commit")):
    if not isinstance(ctx, dict): raise ValidationError("context must be an object", "CONTEXT_REQUIRED")
    missing=[k for k in keys if not ctx.get(k)]
    if missing: raise ValidationError("missing context: "+", ".join(missing), "CONTEXT_REQUIRED", {"missing":missing})

def _obj(value, field):
    if not isinstance(value, dict): raise ValidationError(f"{field} must be object")

def _require_string(value, field):
    if not isinstance(value, str) or not value.strip(): raise ValidationError(f"{field} must be a non-empty string")

def _require_string_list(value, field):
    if not isinstance(value, list) or any(not isinstance(item, str) or not item.strip() for item in value):
        raise ValidationError(f"{field} must be an array of non-empty strings")

def _validate_entry_rule(rule):
    _obj(rule, "entry_rule")
    for key in ("repository_name", "path"): _require_string(rule.get(key), f"entry_rule.{key}")
    selectors = ("package_starts_with", "class_name_equals", "method_name_equals")
    if not any(rule.get(key) for key in selectors): raise ValidationError("entry_rule requires at least one code selector")
    for key in selectors:
        if key in rule and rule[key] is not None: _require_string(rule[key], f"entry_rule.{key}")

def _validate_nested_objects(value, field, evidence_ids):
    if not isinstance(value, list): raise ValidationError(f"{field} must be an array")
    for item in value:
        _obj(item, field)
        if "evidence_refs" in item and not set(item["evidence_refs"]) <= evidence_ids:
            raise ValidationError(f"{field}.evidence_refs must exist", "not_found")

def validate_evidence(e, ctx):
    required=("evidence_id","repository_id","evidence_type","source_revision","extractor")
    miss=[k for k in required if not e.get(k)]
    if miss: raise ValidationError("missing evidence fields: "+", ".join(miss))
    if e["evidence_type"] not in EVIDENCE_TYPES: raise ValidationError("invalid evidence_type")
    if e["repository_id"] != ctx["repository_id"] or e["source_revision"] != ctx["target_commit"]:
        raise ValidationError("evidence version context mismatch", "version_mismatch")
    if any(e.get(key) in (None, "") for key in ("file_path", "start_line", "end_line")):
        raise ValidationError("evidence range fields required: file_path, start_line, end_line")
    if e["evidence_type"] == "call_site" and any(not e.get(key) for key in ("from_node_id", "to_node_id")):
        raise ValidationError("call_site endpoint fields required: from_node_id, to_node_id")
    if e.get("start_line") is not None and e.get("end_line") is not None and e["start_line"] > e["end_line"]:
        raise ValidationError("invalid evidence range")
    if e.get("snippet") is not None and e.get("snippet_hash"):
        h=hashlib.sha256(e["snippet"].encode()).hexdigest()
        expected=e["snippet_hash"].split(":",1)[-1]
        if h != expected: raise ValidationError("snippet_hash mismatch")

def validate_evidence_refs(refs, evidence_by_id, ctx, field="evidence_refs"):
    refs = tuple(refs or ())
    missing = sorted(set(refs) - set(evidence_by_id))
    if missing: raise ValidationError(f"{field} must be closed", "not_found", {"missing": missing})
    for evidence_id in refs:
        evidence = evidence_by_id[evidence_id]
        if evidence["repository_id"] != ctx["repository_id"] or evidence["source_revision"] != ctx["target_commit"]:
            raise ValidationError(f"{field} version context mismatch", "version_mismatch")

def validate_semantic_confirmation(arguments, current, evidence_by_id, ctx):
    if not arguments.get("confirmed_by"): raise ValidationError("confirmed_by is required")
    if arguments.get("expected_version") != current["version"]: raise ValidationError("semantic version conflict", "version_conflict", retryable=True)
    if current["status"] != "candidate": raise ValidationError("only candidate semantic can be confirmed")
    if current["stale"]: raise ValidationError("stale semantic cannot be confirmed")
    validate_evidence_refs(current["evidence_refs"], evidence_by_id, ctx)

def validate_node(n, ctx):
    required=("node_id","repository_id","kind","name","qualified_name","file_path","start_line","end_line","language","payload","evidence_refs")
    miss=[k for k in required if k not in n or n[k] is None]
    if miss: raise ValidationError("missing node fields: "+", ".join(miss))
    if n["repository_id"] != ctx["repository_id"] or n.get("target_commit",ctx["target_commit"]) != ctx["target_commit"]: raise ValidationError("node version context mismatch", "version_mismatch")
    if n["kind"] not in NODE_KINDS: raise ValidationError("invalid node kind")
    if n["start_line"] > n["end_line"]: raise ValidationError("invalid node range")
    _obj(n["payload"], "payload")
    missing=PAYLOAD_REQUIRED[n["kind"]]-set(n["payload"])
    if missing: raise ValidationError(f"payload missing for {n['kind']}: "+", ".join(sorted(missing)))
    if n["kind"] == "Integration": _validate_integration_payload(n["payload"])
    if n.get("signature") is None and n.get("sub_kind","") in {"method","constructor","service_method"}: raise ValidationError("signature required for method node")

def validate_edge(e, ctx, node_kinds):
    required=("edge_id","repository_id","from_node_id","to_node_id","edge_type","semantics","evidence_level","is_heuristic","evidence_refs","status","stale")
    miss=[k for k in required if k not in e]
    if miss: raise ValidationError("missing edge fields: "+", ".join(miss))
    if e["repository_id"] != ctx["repository_id"] or e.get("target_commit",ctx["target_commit"]) != ctx["target_commit"]: raise ValidationError("edge version context mismatch", "version_mismatch")
    pair=(node_kinds.get(e["from_node_id"]), node_kinds.get(e["to_node_id"]))
    if e["edge_type"] not in EDGE_MATRIX.get(pair,set()): raise ValidationError("edge type violates relation matrix", "relation_matrix_violation")
    if e["evidence_level"] == "ai_inferred" and (not e["is_heuristic"] or not e["evidence_refs"]): raise ValidationError("AI edge requires heuristic flag and evidence")
    _obj(e["semantics"], "semantics")
    if any(not e["semantics"].get(k) for k in ("summary","interaction_role","impact")): raise ValidationError("edge semantics requires summary, interaction_role and impact")
    if e["edge_type"] in {"calls","dispatches","reads","writes","transforms","calls_external","publishes"} and not e.get("call_sites"): raise ValidationError("call_sites required for this edge type")
    if e["stale"] and not e.get("stale_reason"): raise ValidationError("stale_reason required when edge is stale")

def validate_semantic(s, ctx, node_ids):
    required=("semantic_id","node_id","repository_id","summary","business_terms","semantic_source","evidence_refs","status")
    miss=[k for k in required if k not in s]
    if miss: raise ValidationError("missing semantic fields: "+", ".join(miss))
    if s["node_id"] not in node_ids: raise ValidationError("semantic node not found", "not_found")
    if s["repository_id"] != ctx["repository_id"] or s.get("target_commit",ctx["target_commit"]) != ctx["target_commit"]: raise ValidationError("semantic version context mismatch", "version_mismatch")
    if s["status"] != "candidate" or s["semantic_source"] != "ai_inferred": raise ValidationError("only ai_inferred candidate semantics are accepted")
    if not isinstance(s["business_terms"], list) or not s["business_terms"]: raise ValidationError("business_terms must be a non-empty array")
    for term in s["business_terms"]:
        if not isinstance(term, dict) or any(not term.get(k) for k in ("term","normalized_term","match_type","evidence_refs")):
            raise ValidationError("business_terms entries require term, normalized_term, match_type and evidence_refs")

def _business_record(record, ctx, evidence_ids, required, statuses=(BUSINESS_CANDIDATE_STATUS,)):
    missing=[key for key in required if key not in record or record[key] is None]
    if missing: raise ValidationError("missing business fields: "+", ".join(missing))
    if record.get("repository_id") != ctx["repository_id"] or record.get("target_commit") != ctx["target_commit"]: raise ValidationError("business version context mismatch", "version_mismatch")
    if record.get("status") not in statuses or record.get("source") != BUSINESS_AI_SOURCE: raise ValidationError("business records must be ai_inferred candidates")
    if not set(record.get("evidence_refs",[])) <= evidence_ids: raise ValidationError("business evidence_refs must exist", "not_found")

def validate_business_candidates(candidates, ctx, evidence_ids):
    if not isinstance(candidates, list): raise ValidationError("candidates must be an array")
    for candidate in candidates:
        _business_record(candidate, ctx, evidence_ids, ("evidence_refs", "status", "source"))

def validate_business_directory(directory, ctx, evidence_ids):
    for key, identifier, required in (("scopes","scope_id",("scope_id","name","summary","evidence_refs","status","source")),("domains","domain_id",("domain_id","scope_id","name","summary","evidence_refs","status","source")),("concepts","concept_id",("concept_id","domain_id","name","normalized_name","summary","evidence_refs","status","source"))):
        if not isinstance(directory.get(key),list): raise ValidationError(f"{key} must be an array")
        for record in directory[key]:
            _business_record(record,ctx,evidence_ids,required)
            if key == "concepts":
                if record.get("type", "flow") not in BUSINESS_CONCEPT_TYPES: raise ValidationError("invalid business concept type")
                _require_string_list(record.get("aliases", []), "concept.aliases")
                if not isinstance(record.get("entry_rules", []), list): raise ValidationError("concept.entry_rules must be an array")
                for rule in record.get("entry_rules", []): _validate_entry_rule(rule)
    scope_ids={record["scope_id"] for record in directory["scopes"]}
    if any(record["scope_id"] not in scope_ids for record in directory["domains"]): raise ValidationError("domain scope not found")
    domain_ids={record["domain_id"] for record in directory["domains"]}
    if any(record["domain_id"] not in domain_ids for record in directory["concepts"]): raise ValidationError("concept domain not found")

def validate_business_contexts(contexts, ctx, concept_ids, node_ids, evidence_ids):
    if not isinstance(contexts, list): raise ValidationError("contexts must be an array")
    for record in contexts:
        _business_record(record,ctx,evidence_ids,("context_id","concept_id","name","summary","trigger_node_ids","evidence_refs","status","source"))
        if record["concept_id"] not in concept_ids: raise ValidationError("context concept not found", "not_found")
        if not set(record["trigger_node_ids"]) <= node_ids: raise ValidationError("context trigger node not found", "not_found")

def validate_business_mapping(mapping, ctx, directory, contexts, node_ids, edge_ids, evidence_ids):
    required=("mapping_id","biz_id","scope_id","domain_id","concept_id","context_id","document_type","title","requirement","summary","preconditions","trigger","steps","state_changes","data_changes","side_effects","nodes","edges","evidence_refs","status","source","created_at","updated_at")
    _business_record(mapping,ctx,evidence_ids,required,("candidate", "accepted"))
    _obj(mapping["trigger"], "trigger")
    for field in ("preconditions", "state_changes", "data_changes", "side_effects"):
        _validate_nested_objects(mapping[field], field, evidence_ids)
    if "related_mappings" in mapping: _require_string_list(mapping["related_mappings"], "related_mappings")
    if "evidence_refs" in mapping["trigger"] and not set(mapping["trigger"]["evidence_refs"]) <= evidence_ids:
        raise ValidationError("trigger.evidence_refs must exist", "not_found")
    if mapping["document_type"] not in BUSINESS_DOCUMENT_TYPES: raise ValidationError("invalid business document_type")
    scopes={item["scope_id"]:item for item in directory["scopes"]}
    domains={item["domain_id"]:item for item in directory["domains"]}
    concepts={item["concept_id"]:item for item in directory["concepts"]}
    context_by_id={item["context_id"]:item for item in contexts}
    if mapping["scope_id"] not in scopes or mapping["domain_id"] not in domains or mapping["concept_id"] not in concepts or mapping["context_id"] not in context_by_id: raise ValidationError("business directory reference not found", "not_found")
    if domains[mapping["domain_id"]]["scope_id"] != mapping["scope_id"] or concepts[mapping["concept_id"]]["domain_id"] != mapping["domain_id"] or context_by_id[mapping["context_id"]]["concept_id"] != mapping["concept_id"]: raise ValidationError("business directory hierarchy mismatch", "validation_error")
    if not mapping["steps"]: raise ValidationError("business mapping requires steps")
    step_ids=set(); derived_nodes={}; derived_edges={}
    for index, step in enumerate(mapping["steps"],1):
        if not step.get("step_id") or step["step_id"] in step_ids or step.get("order")!=index: raise ValidationError("invalid business mapping step order")
        step_ids.add(step["step_id"])
        if step.get("step_type") not in BUSINESS_MAPPING_STEP_TYPES: raise ValidationError("invalid business mapping step_type")
        _require_string(step.get("summary"), "step.summary")
        for field in ("preconditions", "state_changes", "data_changes", "side_effects"):
            if field in step: _validate_nested_objects(step[field], f"step.{field}", evidence_ids)
        if "related_mappings" in step: _require_string_list(step["related_mappings"], "step.related_mappings")
        if not step.get("node_ids") or not step.get("evidence_refs") or not step.get("source_read_refs"): raise ValidationError("business mapping step requires node_ids, evidence_refs and source_read_refs")
        if not set(step["node_ids"]) <= node_ids or not set(step.get("edge_ids",[])) <= edge_ids or not set(step["evidence_refs"]) <= evidence_ids: raise ValidationError("business mapping step references not found", "not_found")
        if not set(step.get("depends_on",[])) <= step_ids: raise ValidationError("business mapping step dependency not found")
        for node_id in step["node_ids"]: derived_nodes.setdefault(node_id,set()).add(step["step_id"])
        for edge_id in step.get("edge_ids",[]): derived_edges.setdefault(edge_id,set()).add(step["step_id"])
    actual_nodes={item.get("node_id"):set(item.get("step_ids",[])) for item in mapping["nodes"]}; actual_edges={item.get("edge_id"):set(item.get("step_ids",[])) for item in mapping["edges"]}
    if actual_nodes != derived_nodes or actual_edges != derived_edges: raise ValidationError("business mapping derived indexes do not match steps")
    if mapping.get("status")=="stale" and not mapping.get("stale_reason"): raise ValidationError("stale_reason required when mapping is stale")

def validate_business_coverage(coverage,ctx):
    required=("coverage_id","run_id","repository_id","target_commit","report","status","recorded_at")
    missing=[key for key in required if key not in coverage or coverage[key] is None]
    if missing: raise ValidationError("missing business coverage fields: "+", ".join(missing))
    if coverage["repository_id"] != ctx["repository_id"] or coverage["target_commit"] != ctx["target_commit"]: raise ValidationError("business coverage version context mismatch", "version_mismatch")
