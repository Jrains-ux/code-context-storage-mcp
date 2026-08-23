from ..contracts import GRAPH_DIRECTIONS
from ..validators import ValidationError
from . import Handler
from ..execution_context import build_execution_context, query_response


class GraphReadsHandler(Handler):
    def search_nodes(self, arguments):
        repository_id, target_commit = arguments.get("repository_id"), arguments.get("target_commit")
        terms = arguments.get("terms")
        if not repository_id or not target_commit or not isinstance(terms, list) or not terms:
            raise ValidationError("search_nodes requires non-empty terms")
        limit = arguments.get("limit", 20)
        if not isinstance(limit, int) or isinstance(limit, bool) or not 1 <= limit <= 100:
            raise ValidationError("limit must be between 1 and 100")
        snapshot = self.store.resolve_published_snapshot(repository_id, target_commit, arguments.get("snapshot_id"))
        execution = build_execution_context(repository_id=repository_id, source_revision=target_commit, snapshot_id=snapshot["snapshot_id"], config_version=snapshot.get("config_version"))
        normalized = list(dict.fromkeys(term.strip().lower() for term in terms if isinstance(term, str) and term.strip()))
        rows = self.store.search_nodes(execution.query_context, normalized, limit)
        return query_response({"nodes": rows, "matched_terms": sorted({term for row in rows for term in row.get("matched_terms", [])}), "score": sum(row.get("score", 0) for row in rows), "evidence_refs": sorted({ref for row in rows for ref in row.get("evidence_refs", [])}), "repository_id": repository_id, "target_commit": target_commit}, execution, truncated=len(rows) >= limit, truncation_reasons=["result_limit_reached"] if len(rows) >= limit else [])

    def get_edges(self, arguments):
        repository_id, target_commit = arguments.get("repository_id"), arguments.get("target_commit")
        if not repository_id or not target_commit: raise ValidationError("get_edges requires repository_id and target_commit")
        snapshot = self.store.resolve_published_snapshot(repository_id, target_commit, arguments.get("snapshot_id"))
        execution = build_execution_context(repository_id=repository_id, source_revision=target_commit, snapshot_id=snapshot["snapshot_id"], config_version=snapshot.get("config_version"))
        rows = self.store.query_edges(execution.query_context, arguments.get("edge_ids"), arguments.get("from_node_ids"), arguments.get("to_node_ids"), arguments.get("edge_types"))
        found = {row["edge_id"] for row in rows}; requested = arguments.get("edge_ids") or []
        return query_response({"edges": rows, "missing_edge_ids": [item for item in requested if item not in found], "repository_id": repository_id, "target_commit": target_commit}, execution)

    def find_paths(self, arguments):
        return self._graph_operation(arguments, "find_paths")

    def analyze_impact(self, arguments):
        direction = arguments.get("direction", "both")
        if direction not in GRAPH_DIRECTIONS: raise ValidationError("direction must be out, in, or both", "VALIDATION_ERROR")
        return self._graph_operation(arguments, "analyze_impact")

    def traverse_graph(self, arguments):
        return self._graph_operation(arguments, "traverse_graph")

    def _graph_operation(self, arguments, operation):
        repository_id, target_commit = arguments.get("repository_id"), arguments.get("target_commit")
        starts = arguments.get("start_node_ids") or ([arguments["from_node_id"]] if arguments.get("from_node_id") else ([arguments["node_id"]] if arguments.get("node_id") else []))
        if not repository_id or not target_commit or not starts: raise ValidationError(f"{operation} requires a start node", "VALIDATION_ERROR")
        depth = arguments.get("depth", 3)
        if not isinstance(depth, int) or isinstance(depth, bool) or not 0 <= depth <= 10: raise ValidationError("depth must be between 0 and 10", "VALIDATION_ERROR")
        snapshot = self.store.resolve_published_snapshot(repository_id, target_commit, arguments.get("snapshot_id"))
        execution = build_execution_context(repository_id=repository_id, source_revision=target_commit, snapshot_id=snapshot["snapshot_id"], config_version=snapshot.get("config_version"))
        graph = self.store.graph(execution.query_context, starts, arguments.get("direction", "both"), depth, arguments.get("edge_types"), arguments.get("node_budget", 100), arguments.get("edge_budget", 200))
        if operation == "find_paths":
            target = arguments.get("to_node_id")
            if target:
                graph["nodes"] = [node for node in graph["nodes"] if node["node_id"] == target or node["node_id"] in starts]
                graph["edges"] = [edge for edge in graph["edges"] if edge["from_node_id"] in {node["node_id"] for node in graph["nodes"]} and edge["to_node_id"] in {node["node_id"] for node in graph["nodes"]}]
            return query_response({"paths": [{"node_ids": [node["node_id"] for node in graph["nodes"]], "edge_ids": [edge["edge_id"] for edge in graph["edges"]], "length": len(graph["edges"])}], "truncated": graph["truncated"], "repository_id": repository_id, "target_commit": target_commit}, execution, truncated=graph["truncated"], truncation_reasons=graph.get("truncation_reasons", []))
        return query_response({"nodes": graph["nodes"], "edges": graph["edges"], "impact_direction": arguments.get("direction", "both"), "repository_id": repository_id, "target_commit": target_commit}, execution, truncated=graph["truncated"], truncation_reasons=graph.get("truncation_reasons", []))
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
        execution = build_execution_context(repository_id=repository_id, source_revision=target_commit, snapshot_id=self.store.resolve_published_snapshot(repository_id, target_commit, arguments.get("snapshot_id"))["snapshot_id"])
        matches = self.store.semantic_terms(execution.query_context, terms, arguments.get("concept_id"), arguments.get("node_ids"), statuses, limit)
        matched_terms = {item["query_term"] for item in matches}
        return query_response({"matches": matches, "unmatched_terms": [term for term in terms if term.strip().lower() not in matched_terms], "result_class": "candidate_structure" if "candidate" in statuses else "accepted_semantics", "repository_id": repository_id, "target_commit": target_commit}, execution, truncated=len(matches) >= limit, truncation_reasons=["result_limit_reached"] if len(matches) >= limit else [])

    def rebuild_semantic_index(self, arguments):
        repository_id = arguments["repository_id"]; target_commit = arguments["target_commit"]
        return self.store.semantic_term_rebuild(repository_id, target_commit, arguments.get("include_statuses")) | {"repository_id": repository_id, "target_commit": target_commit}

    def get_nodes(self, arguments):
        if not arguments.get("repository_id") or not arguments.get("target_commit") or "node_ids" not in arguments:
            raise ValidationError("missing required node_batch_get parameters")
        c = {"repository_id": arguments["repository_id"], "target_commit": arguments["target_commit"]}
        snapshot = self.store.resolve_published_snapshot(c["repository_id"], c["target_commit"], arguments.get("snapshot_id"))
        execution = build_execution_context(repository_id=c["repository_id"], source_revision=c["target_commit"], snapshot_id=snapshot["snapshot_id"], config_version=snapshot.get("config_version"))
        rows = self.store.nodes(execution.query_context, arguments["node_ids"], arguments.get("file_path")); found = {row["node_id"] for row in rows}
        return query_response({"nodes": rows, "missing_node_ids": [item for item in arguments["node_ids"] if item not in found], "repository_id": c["repository_id"], "target_commit": c["target_commit"]}, execution)

    def get_evidence(self, arguments):
        if not arguments.get("repository_id") or not arguments.get("target_commit") or "evidence_ids" not in arguments:
            raise ValidationError("missing required evidence_batch_get parameters")
        c = {"repository_id": arguments["repository_id"], "target_commit": arguments["target_commit"]}
        snapshot = self.store.resolve_published_snapshot(c["repository_id"], c["target_commit"], arguments.get("snapshot_id"))
        execution = build_execution_context(repository_id=c["repository_id"], source_revision=c["target_commit"], snapshot_id=snapshot["snapshot_id"], config_version=snapshot.get("config_version"))
        rows = self.store.evidence(c, arguments["evidence_ids"]); found = {row["evidence_id"] for row in rows}
        if not arguments.get("include_snippet"):
            for row in rows: row.pop("snippet", None)
        return query_response({"evidence": rows, "missing_evidence_ids": [item for item in arguments["evidence_ids"] if item not in found], "repository_id": c["repository_id"], "target_commit": c["target_commit"]}, execution, degraded=bool(found and len(found) < len(arguments["evidence_ids"])), degradation_reasons=["evidence_partial"] if found and len(found) < len(arguments["evidence_ids"]) else [])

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
