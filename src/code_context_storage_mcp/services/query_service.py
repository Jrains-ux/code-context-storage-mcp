from __future__ import annotations

import unicodedata
import uuid

from ..execution_context import build_execution_context
from ..validators import ValidationError
from ..services.query_trace_service import QueryTraceService
from ..services.semantic_query_service import SemanticQueryService
from ..services.query_analysis import find_simple_paths, classify_impact


class QueryService:
    def __init__(self, store, trace: QueryTraceService):
        self.store = store
        self.trace = trace
        self.semantic = SemanticQueryService()

    @staticmethod
    def _terms(value: str):
        normalized = unicodedata.normalize("NFKC", value or "").casefold().strip()
        return normalized, [part for part in normalized.replace("，", " ").replace("，", " ").split() if part]

    def query(self, arguments):
        required = [key for key in ("operation_id", "repository_id", "snapshot_id", "source_revision", "query") if not arguments.get(key)]
        if required:
            raise ValidationError("query missing required fields", "CONTEXT_REQUIRED", {"missing": required})
        repository_id = arguments["repository_id"]
        source_revision = arguments["source_revision"]
        if arguments.get("target_commit") and arguments["target_commit"] != source_revision:
            raise ValidationError("source_revision and target_commit must match", "VERSION_MISMATCH")
        snapshot = self.store.resolve_published_snapshot(repository_id, source_revision, arguments["snapshot_id"])
        if snapshot["snapshot_id"] != arguments["snapshot_id"]:
            raise ValidationError("snapshot is not the requested published snapshot", "SNAPSHOT_NOT_PUBLISHED")
        trace_id = "trace-" + uuid.uuid4().hex
        execution = build_execution_context(repository_id=repository_id, source_revision=source_revision,
            snapshot_id=snapshot["snapshot_id"], config_version=arguments.get("config_version") or snapshot.get("config_version") or "legacy-config",
            tool_version=arguments.get("tool_version") or "storage-mcp/0.1", query_trace_id=trace_id)
        self.trace.start(trace_id=trace_id, repository_id=repository_id, snapshot_id=snapshot["snapshot_id"], source_revision=source_revision, operation_id=arguments["operation_id"])
        term_plan = self.semantic.normalize(arguments["query"])
        normalized, terms = term_plan["normalized_query"], term_plan["normalized_terms"]
        term_plan["intent"] = self.semantic.intent(normalized)
        options = arguments.get("options") or {}
        provider_available = options.get("semantic_provider") not in {"unavailable", "timeout", "failure"}
        try:
            refined = self.semantic.refine(term_plan, provider_available=provider_available)
        except Exception:
            refined = {**term_plan, "round": 2, "expanded_terms": [], "provider": "unavailable",
                       "degraded": True, "degradation_reasons": ["SEMANTIC_EXPANSION_INCOMPLETE"]}
        self.trace.event(trace_id, tool_name="intent", operation_id=arguments["operation_id"], request={"query": arguments["query"]}, output=term_plan)
        self.trace.event(trace_id, tool_name="term_refinement", operation_id=arguments["operation_id"], request={"terms": terms}, output=refined, degraded=refined["degraded"])
        terms = refined.get("expanded_terms") or terms
        context = execution.query_context
        candidates = []
        if arguments.get("mapping_id"):
            candidates = self.store.query_business_mappings_by_status(context, arguments.get("context_id"), [arguments["mapping_id"]], ("accepted",), accepted_only=True)
        else:
            candidates = self.store.query_business_mappings_by_status(context, arguments.get("context_id"), None, ("accepted",), accepted_only=True)
            if terms:
                fts = self.store.search_business_fts(context, " ".join(terms), ["mapping"], statuses=("accepted",), limit=100, offset=0, match="OR")
                ids = {item["entity_id"] for item in fts.get("items", [])}
                if ids:
                    candidates = [item for item in candidates if item["mapping_id"] in ids]
        self.trace.event(trace_id, tool_name="business_mapping_search", operation_id=arguments["operation_id"], request={"terms": terms, "accepted_only": True}, output={"count": len(candidates)})
        if len(candidates) > 1 and not arguments.get("context_id"):
            options = [{"context_id": item.get("context_id"), "mapping_id": item.get("mapping_id"), "match_reasons": ["accepted_mapping"]} for item in candidates]
            return self._response({"status": "disambiguation_required", "business_refs": [], "candidates": options, "nodes": [], "edges": [], "paths": [], "evidence_refs": [], "confidence": "candidate"}, execution, degraded=False)
        node_ids = []
        edge_ids = []
        business_refs = []
        for mapping in candidates:
            business_refs.append(mapping)
            node_ids.extend(item if isinstance(item, str) else item.get("node_id") for item in mapping.get("nodes", []))
            edge_ids.extend(item if isinstance(item, str) else item.get("edge_id") for item in mapping.get("edges", []))
        node_ids = list(dict.fromkeys(item for item in node_ids if item))
        edge_ids = list(dict.fromkeys(item for item in edge_ids if item))
        if not node_ids:
            rows = self.store.semantic_terms(context, terms, None, None, ("accepted", "candidate"), 100)
            node_ids = list(dict.fromkeys(item["node_id"] for item in rows))
            self.trace.event(trace_id, tool_name="semantic_search", operation_id=arguments["operation_id"], request={"terms": terms}, output={"count": len(node_ids), "round": 1})
        max_nodes = int(options.get("max_nodes", 100)); max_edges = int(options.get("max_edges", 200)); max_depth = int(options.get("max_depth", 3)); max_paths = int(options.get("max_paths", 20))
        nodes = self.store.nodes(context, node_ids[:max_nodes]) if node_ids else []
        edges = self.store.edges(context, edge_ids[:max_edges]) if edge_ids else []
        graph_truncated = len(node_ids) > max_nodes or len(edge_ids) > max_edges
        paths = []
        impact = {"fan_in": [], "fan_out": [], "impact_classification": {}}
        if nodes and max_depth > 0:
            graph = self.store.graph(context, [node["node_id"] for node in nodes], "both", max_depth, max_nodes, max_edges)
            graph_nodes, graph_edges = graph.get("nodes", []), graph.get("edges", [])
            existing_nodes = {row["node_id"] for row in nodes}
            nodes = list({row["node_id"]: row for row in nodes + graph_nodes}.values())[:max_nodes]
            edges = list({row["edge_id"]: row for row in edges + graph_edges}.values())[:max_edges]
            graph_truncated = graph_truncated or graph.get("truncated", False)
            paths, more_paths = find_simple_paths(nodes, edges, [node["node_id"] for node in nodes[:1]], set(), max_depth, max_paths)
            graph_truncated = graph_truncated or more_paths
            impact = classify_impact(nodes, edges, [node["node_id"] for node in nodes[:1]], "both")
        evidence_ids = list(dict.fromkeys(ref for row in nodes + edges + business_refs for ref in row.get("evidence_refs", []) if isinstance(row, dict)))
        evidence = self.store.evidence(context, evidence_ids) if (arguments.get("options") or {}).get("include_evidence", True) else []
        verification = {"verified": [], "failures": [], "valid": True}
        for row in evidence:
            if row.get("source_revision") != source_revision:
                verification["failures"].append({"evidence_id": row.get("evidence_id"), "reason": "revision_mismatch"})
            else:
                verification["verified"].append(row.get("evidence_id"))
        verification["valid"] = not verification["failures"] and len(verification["verified"]) == len(evidence_ids)
        self.trace.event(trace_id, tool_name="evidence_verify", operation_id=arguments["operation_id"], request={"evidence_ids": evidence_ids}, output=verification, status="ok" if verification["valid"] else "error")
        self.trace.event(trace_id, tool_name="graph/evidence", operation_id=arguments["operation_id"], request={"node_ids": node_ids, "edge_ids": edge_ids}, output={"nodes": len(nodes), "edges": len(edges), "evidence": len(evidence)})
        max_nodes = int(options.get("max_nodes", 100)); truncated = len(node_ids) > max_nodes
        payload = {"status": "ok", "business_refs": business_refs, "nodes": nodes[:max_nodes], "edges": edges,
                   "paths": paths[:max_paths], "impact": impact, "evidence_refs": evidence_ids, "evidence": evidence, "evidence_verification": verification,
                   "confidence": "accepted" if candidates else ("candidate" if node_ids else "unknown"),
                   "total": len(node_ids), "truncated": truncated or graph_truncated,
                   "truncation_reasons": (["node_budget_exceeded"] if truncated else []) + (["graph_budget_exceeded"] if graph_truncated and not truncated else [])}
        return self._response(payload, execution, degraded=refined["degraded"], reasons=refined["degradation_reasons"])

    @staticmethod
    def _intent(normalized):
        if any(word in normalized for word in ("影响", "impact", "受影响")): return "impact_analysis"
        if any(word in normalized for word in ("路径", "path", "流程", "怎么")): return "path_search"
        if any(word in normalized for word in ("调用", "代码", "code")): return "code_search"
        return "business_flow"

    @staticmethod
    def _response(payload, execution, degraded=False, reasons=None):
        from dataclasses import replace
        execution = replace(execution, degraded=degraded, degradation_reasons=list(reasons or []))
        payload.setdefault("degraded", degraded); payload.setdefault("degradation_reasons", list(reasons or []))
        payload["execution_context"] = execution.as_dict()
        return payload
