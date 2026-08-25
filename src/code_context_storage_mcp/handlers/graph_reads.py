from ..contracts import GRAPH_DIRECTIONS
from ..validators import ValidationError, validate_traversal_policy
from ..services.query_analysis import find_simple_paths, classify_impact
from ..services.query_context import resolve_query_context
from . import Handler
from ..execution_context import build_execution_context, query_response


class GraphReadsHandler(Handler):
    def _snapshot_execution(self, arguments):
        frozen = resolve_query_context(arguments) if arguments.get("execution_context") else None
        repository_id = frozen.repository_id if frozen else arguments.get("repository_id")
        target_commit = frozen.target_commit if frozen else arguments.get("target_commit")
        if not repository_id or not target_commit: raise ValidationError("repository_id and target_commit are required", "CONTEXT_REQUIRED")
        snapshot = self.store.resolve_published_snapshot(repository_id, target_commit, frozen.snapshot_id if frozen else arguments.get("snapshot_id"))
        return repository_id, target_commit, build_execution_context(repository_id=repository_id, source_revision=target_commit, snapshot_id=snapshot["snapshot_id"], config_version=snapshot.get("config_version") or "legacy-config")

    def get_edges(self, arguments):
        repository_id, target_commit, execution = self._snapshot_execution(arguments)
        rows = self.store.query_edges(
            execution.query_context,
            arguments.get("edge_ids"),
            arguments.get("from_node_ids"),
            arguments.get("to_node_ids"),
            arguments.get("edge_types"),
        )
        found = {row["edge_id"] for row in rows}
        requested = arguments.get("edge_ids") or []
        return query_response({"edges": rows, "missing_edge_ids": [item for item in requested if item not in found], "repository_id": repository_id, "target_commit": target_commit}, execution)

    def search_semantic_terms(self, arguments):
        repository_id = arguments.get("repository_id")
        target_commit = arguments.get("target_commit")
        terms = arguments.get("terms")
        if not repository_id or not target_commit or not isinstance(terms, list) or not terms or any(not isinstance(term, str) or not term.strip() for term in terms):
            raise ValidationError("semantic_term_search requires non-empty terms")
        limit = arguments.get("limit", 20)
        if not isinstance(limit, int) or isinstance(limit, bool) or not 1 <= limit <= 100:
            raise ValidationError("limit must be between 1 and 100")
        statuses = arguments.get("include_statuses")
        if statuses is None: statuses = ["accepted"]
        if not isinstance(statuses, list) or not statuses or any(status not in {"candidate", "accepted"} for status in statuses):
            raise ValidationError("include_statuses must contain candidate or accepted")
        execution = build_execution_context(repository_id=repository_id, source_revision=target_commit, snapshot_id=self.store.resolve_published_snapshot(repository_id, target_commit, arguments.get("snapshot_id"))["snapshot_id"], config_version="legacy-config")
        matches = self.store.semantic_terms(execution.query_context, terms, arguments.get("concept_id"), arguments.get("node_ids"), statuses, limit)
        matched_terms = {item["query_term"] for item in matches}
        return query_response({"matches": matches, "unmatched_terms": [term for term in terms if term.strip().lower() not in matched_terms], "result_class": "candidate_structure" if "candidate" in statuses else "accepted_semantics", "repository_id": repository_id, "target_commit": target_commit}, execution, truncated=len(matches) >= limit, truncation_reasons=["result_limit_reached"] if len(matches) >= limit else [])

    def rebuild_semantic_index(self, arguments):
        repository_id = arguments["repository_id"]; target_commit = arguments["target_commit"]
        return self.store.semantic_term_rebuild(repository_id, target_commit, snapshot_id=arguments.get("snapshot_id"), include_statuses=arguments.get("include_statuses")) | {"repository_id": repository_id, "target_commit": target_commit}

    def get_nodes(self, arguments):
        if not arguments.get("repository_id") or not arguments.get("target_commit") or "node_ids" not in arguments:
            raise ValidationError("missing required node_batch_get parameters", "CONTEXT_REQUIRED")
        c = {"repository_id": arguments["repository_id"], "target_commit": arguments["target_commit"]}
        snapshot = self.store.resolve_published_snapshot(c["repository_id"], c["target_commit"], arguments.get("snapshot_id"))
        execution = build_execution_context(repository_id=c["repository_id"], source_revision=c["target_commit"], snapshot_id=snapshot["snapshot_id"], config_version=snapshot.get("config_version"))
        rows = self.store.nodes(execution.query_context, arguments["node_ids"], arguments.get("file_path")); found = {row["node_id"] for row in rows}
        return query_response({"nodes": rows, "missing_node_ids": [item for item in arguments["node_ids"] if item not in found], "repository_id": c["repository_id"], "target_commit": c["target_commit"]}, execution)

    def get_evidence(self, arguments):
        if not arguments.get("repository_id") or not arguments.get("target_commit"):
            raise ValidationError("repository_id and target_commit are required", "CONTEXT_REQUIRED")
        c = {"repository_id": arguments["repository_id"], "target_commit": arguments["target_commit"]}
        snapshot = self.store.resolve_published_snapshot(c["repository_id"], c["target_commit"], arguments.get("snapshot_id"))
        c["snapshot_id"] = snapshot["snapshot_id"]
        execution = build_execution_context(repository_id=c["repository_id"], source_revision=c["target_commit"], snapshot_id=snapshot["snapshot_id"], config_version=snapshot.get("config_version"))
        requested = list(dict.fromkeys(arguments.get("evidence_ids") or []))
        if arguments.get("node_ids"):
            node_rows = self.store.nodes(execution.query_context, arguments["node_ids"])
            requested.extend(ref for row in node_rows for ref in row.get("evidence_refs", []))
        if arguments.get("edge_ids"):
            edge_rows = self.store.edges(execution.query_context, arguments["edge_ids"])
            requested.extend(ref for row in edge_rows for ref in row.get("evidence_refs", []))
        requested = list(dict.fromkeys(requested))
        if not requested:
            raise ValidationError("one of evidence_ids, node_ids or edge_ids is required", "EVIDENCE_REQUIRED")
        rows = self.store.evidence(c, requested); found = {row["evidence_id"] for row in rows}
        if not arguments.get("include_snippet"):
            for row in rows: row.pop("snippet", None)
        return query_response({"evidence": rows, "missing_evidence_ids": [item for item in requested if item not in found], "repository_id": c["repository_id"], "target_commit": c["target_commit"]}, execution, degraded=bool(found and len(found) < len(requested)), degradation_reasons=["evidence_partial"] if found and len(found) < len(requested) else [])

    def get_graph_context(self, arguments):
        repository_id, target_commit = arguments.get("repository_id"), arguments.get("target_commit")
        starts=arguments.get("start_node_ids")
        if not repository_id or not target_commit or not isinstance(starts,list) or not starts or any(not isinstance(item,str) or not item for item in starts):
            raise ValidationError("graph_context_get requires repository_id, target_commit and start_node_ids")
        direction=arguments.get("direction","out"); depth=arguments.get("depth",1); node_budget=arguments.get("node_budget",100); edge_budget=arguments.get("edge_budget",200)
        if direction not in GRAPH_DIRECTIONS: raise ValidationError("direction must be out, in, or both")
        if not isinstance(depth,int) or isinstance(depth,bool) or not 0 <= depth <= 10: raise ValidationError("depth must be between 0 and 10")
        if not isinstance(node_budget,int) or isinstance(node_budget,bool) or not 1 <= node_budget <= 1000: raise ValidationError("node_budget must be between 1 and 1000")
        if not isinstance(edge_budget,int) or isinstance(edge_budget,bool) or not 1 <= edge_budget <= 2000: raise ValidationError("edge_budget must be between 1 and 2000")
        include=arguments.get("include",[])
        if not isinstance(include,list) or any(item not in {"node_semantics","evidence"} for item in include): raise ValidationError("include contains an unsupported value")
        stop_sub_kinds=arguments.get("stop_sub_kinds",[])
        if not isinstance(stop_sub_kinds,list) or any(not isinstance(item,str) or not item for item in stop_sub_kinds): raise ValidationError("stop_sub_kinds must be an array of strings")
        edge_types=arguments.get("edge_types")
        if edge_types is not None and (not isinstance(edge_types,list) or any(not isinstance(item,str) or not item for item in edge_types)): raise ValidationError("edge_types must be an array of strings")
        c={"repository_id":repository_id,"target_commit":target_commit}
        snapshot = self.store.resolve_published_snapshot(repository_id, target_commit, arguments.get("snapshot_id"))
        execution = build_execution_context(repository_id=repository_id, source_revision=target_commit, snapshot_id=snapshot["snapshot_id"], config_version=snapshot.get("config_version"))
        graph=self.store.graph(execution.query_context,starts,direction,depth,edge_types,node_budget,edge_budget,stop_sub_kinds)
        nodes,edges=graph["nodes"],graph["edges"]
        ids=[node["node_id"] for node in nodes]
        semantics_for_evidence=self.store.semantics(execution.query_context,ids) if "evidence" in include or "node_semantics" in include else []
        semantics=semantics_for_evidence if "node_semantics" in include else []
        evidence_ids=[]
        for item in nodes+edges+semantics_for_evidence:
            for ref in item.get("evidence_refs",[]):
                if ref not in evidence_ids:evidence_ids.append(ref)
        evidence=self.store.evidence(execution.query_context,evidence_ids) if "evidence" in include else []
        summary={"observed_triggers":[],"state_changes":[],"data_changes":[],"side_effects":[]}
        def add(key,value):
            if isinstance(value,list): values=value
            elif value: values=[value]
            else: values=[]
            for item in values:
                if item not in summary[key]:summary[key].append(item)
        for node in nodes:
            payload=node.get("payload",{})
            if node.get("kind")=="Trigger": add("observed_triggers",payload.get("summary") or payload.get("trigger_kind"))
            add("state_changes",payload.get("state_changes"))
            for field in ("data_changes","reads","writes","transforms"): add("data_changes",payload.get(field))
            for field in ("calls_external","publishes","side_effects"): add("side_effects",payload.get(field))
        for semantic in semantics: add("observed_triggers",semantic.get("summary") if "trigger" in semantic.get("summary","").lower() else None)
        for edge in edges:
            if edge.get("edge_type") in {"calls_external","publishes"}: add("side_effects",edge.get("semantics",{}).get("summary"))
            if edge.get("edge_type") in {"reads","writes","transforms"}: add("data_changes",edge.get("semantics",{}).get("summary"))
        graph.update({"node_semantics":semantics,"evidence":evidence,"semantic_summary":summary})
        return query_response({**graph,"repository_id":repository_id,"target_commit":target_commit}, execution, truncated=graph.get("truncated"), truncation_reasons=graph.get("truncation_reasons", [graph["truncation_reason"]] if graph.get("truncation_reason") else []), degraded=bool(include and "evidence" in include and evidence_ids and not evidence), degradation_reasons=["evidence_partial"] if include and "evidence" in include and evidence_ids and not evidence else [])

    def search_nodes(self, arguments):
        repository_id, target_commit, execution = self._snapshot_execution(arguments)
        terms = arguments.get("terms") or str(arguments.get("query_text", "")).split()
        terms = [term.strip().lower() for term in terms if isinstance(term, str) and term.strip()]
        if not terms: raise ValidationError("query_text or terms is required")
        limit = arguments.get("limit", 20)
        if not isinstance(limit, int) or isinstance(limit, bool) or not 1 <= limit <= 100: raise ValidationError("limit must be between 1 and 100")
        raw = self.store.semantic_terms(execution.query_context, terms, arguments.get("filters", {}).get("concept_id"), arguments.get("filters", {}).get("node_ids"), ("accepted", "candidate"), 100000)
        grouped = {}
        for item in raw:
            key = (item["node_id"], item["semantic_id"])
            match = grouped.setdefault(key, {**item, "matched_terms": [], "match_reasons": [], "business_refs": [], "evidence_refs": []})
            if item["query_term"] not in match["matched_terms"]: match["matched_terms"].append(item["query_term"])
            match["match_reasons"].append({"term": item["query_term"], "match_type": "semantic_term"})
        matches = sorted(grouped.values(), key=lambda item: (-len(item["matched_terms"]), item["node_id"], item["semantic_id"]))
        for item in matches:
            semantics = self.store.semantics(execution.query_context, [item["node_id"]], include_stale=True)
            semantic = next((s for s in semantics if s["semantic_id"] == item["semantic_id"]), {})
            item["evidence_refs"] = semantic.get("evidence_refs", [])
            item["score"] = len(item["matched_terms"])
        return query_response({"matches": matches[:limit], "normalized_terms": terms, "matched_terms": sorted({t for m in matches for t in m["matched_terms"]}), "match_reasons": [reason for m in matches[:limit] for reason in m["match_reasons"]], "unmatched_terms": [t for t in terms if not any(t in m["matched_terms"] for m in matches)], "semantic_ids": [m["semantic_id"] for m in matches[:limit]], "business_refs": [], "evidence_refs": sorted({ref for m in matches[:limit] for ref in m["evidence_refs"]}), "total": len(matches), "retrieval_stage": "semantic", "repository_id": repository_id, "target_commit": target_commit}, execution, truncated=len(matches) > limit, truncation_reasons=["result_limit_reached"] if len(matches) > limit else [])

    def _traversal_budget_guard(self, arguments):
        policy = arguments.get("traversal_policy")
        if not isinstance(policy, dict):
            return
        for key in ("max_nodes", "max_edges", "node_budget", "edge_budget"):
            value = policy.get(key)
            if isinstance(value, int) and not isinstance(value, bool) and value <= 0:
                raise ValidationError(f"{key} must be a positive integer", "TRAVERSAL_BUDGET_EXCEEDED", {"field": key, "value": value})

    def traverse_graph(self, arguments):
        self._traversal_budget_guard(arguments)
        repository_id, target_commit, execution = self._snapshot_execution(arguments)
        policy = validate_traversal_policy(arguments.get("traversal_policy"))
        starts = arguments.get("start_node_ids") or arguments.get("node_ids")
        if not isinstance(starts, list) or not starts: raise ValidationError("start_node_ids is required")
        graph = self.store.graph(execution.query_context, starts, policy["direction"], policy["max_depth"], policy["allowed_edge_types"], policy["max_nodes"], policy["max_edges"], policy["stop_node_kinds"])
        return query_response({**graph, "repository_id": repository_id, "target_commit": target_commit, "semantic_summary": {}}, execution, truncated=graph["truncated"], truncation_reasons=graph["truncation_reasons"])

    def find_paths(self, arguments):
        self._traversal_budget_guard(arguments)
        repository_id, target_commit, execution = self._snapshot_execution(arguments)
        policy = validate_traversal_policy(arguments.get("traversal_policy"))
        starts = arguments.get("start_node_ids") or ([arguments["from_node_id"]] if arguments.get("from_node_id") else [])
        targets = set(arguments.get("target_node_ids") or ([arguments["to_node_id"]] if arguments.get("to_node_id") else []))
        graph = self.store.graph(execution.query_context, starts, "out", policy["max_depth"], policy["allowed_edge_types"], policy["max_nodes"], policy["max_edges"], policy["stop_node_kinds"])
        paths, more = find_simple_paths(graph["nodes"], graph["edges"], starts, targets, policy["max_depth"], arguments.get("max_paths", 20))
        return query_response({"paths": paths, "repository_id": repository_id, "target_commit": target_commit}, execution, truncated=graph["truncated"] or more, truncation_reasons=graph["truncation_reasons"] + (["max_paths_reached"] if more else []))

    def analyze_impact(self, arguments):
        self._traversal_budget_guard(arguments)
        repository_id, target_commit, execution = self._snapshot_execution(arguments)
        policy = validate_traversal_policy(arguments.get("traversal_policy"))
        starts = arguments.get("start_node_ids") or arguments.get("node_ids") or ([arguments["node_id"]] if arguments.get("node_id") else [])
        direction = arguments.get("direction", policy["direction"])
        graph = self.store.graph(execution.query_context, starts, direction, policy["max_depth"], policy["allowed_edge_types"], policy["max_nodes"], policy["max_edges"], policy["stop_node_kinds"])
        impact = classify_impact(graph["nodes"], graph["edges"], starts, direction)
        return query_response({**impact, "nodes": graph["nodes"], "edges": graph["edges"], "repository_id": repository_id, "target_commit": target_commit}, execution, truncated=graph["truncated"], truncation_reasons=graph["truncation_reasons"])

    def code_context_get(self, arguments):
        graph = self.traverse_graph(arguments)
        mappings = self.store.query_business_mappings({"repository_id": arguments["repository_id"], "target_commit": arguments["target_commit"]}, arguments.get("context_id"), statuses=("accepted", "candidate")) if arguments.get("context_id") else []
        accepted = [m for m in mappings if m.get("status") == "accepted"]
        candidates = [m for m in mappings if m.get("status") == "candidate"]
        return {**graph, "confirmed_business_refs": accepted, "candidate_structure": candidates, "temporary_graph": {"nodes": graph.get("nodes", []), "edges": graph.get("edges", [])}}
