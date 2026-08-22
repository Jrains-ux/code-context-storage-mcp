import hashlib, json
from .contracts import NODE_KINDS, PAYLOAD_REQUIRED, EDGE_MATRIX

class ValidationError(ValueError):
    def __init__(self, message, code="validation_error", details=None, retryable=False):
        super().__init__(message); self.code=code; self.details=details or {}; self.retryable=retryable

def context(ctx, keys=("repository_id", "target_commit")):
    if not isinstance(ctx, dict): raise ValidationError("context must be an object")
    missing=[k for k in keys if not ctx.get(k)]
    if missing: raise ValidationError("missing context: "+", ".join(missing), details={"missing":missing})

def _obj(value, field):
    if not isinstance(value, dict): raise ValidationError(f"{field} must be object")

def validate_evidence(e, ctx):
    required=("evidence_id","repository_id","evidence_type","source_revision","extractor")
    miss=[k for k in required if not e.get(k)]
    if miss: raise ValidationError("missing evidence fields: "+", ".join(miss))
    if e["repository_id"] != ctx["repository_id"] or e["source_revision"] != ctx["target_commit"]:
        raise ValidationError("evidence version context mismatch", "version_mismatch")
    if e.get("start_line") is not None and e.get("end_line") is not None and e["start_line"] > e["end_line"]:
        raise ValidationError("invalid evidence range")
    if e.get("snippet") is not None and e.get("snippet_hash"):
        h=hashlib.sha256(e["snippet"].encode()).hexdigest()
        if h != e["snippet_hash"]: raise ValidationError("snippet_hash mismatch")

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
