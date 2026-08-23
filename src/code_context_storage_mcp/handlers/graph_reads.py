from ..contracts import GRAPH_DIRECTIONS
from ..validators import ValidationError
from . import Handler


class GraphReadsHandler(Handler):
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
        matches = self.store.semantic_terms({"repository_id": repository_id, "target_commit": target_commit}, terms, arguments.get("concept_id"), arguments.get("node_ids"), statuses, limit)
        matched_terms = {item["query_term"] for item in matches}
        return {"matches": matches, "unmatched_terms": [term for term in terms if term.strip().lower() not in matched_terms], "truncated": len(matches) >= limit, "repository_id": repository_id, "target_commit": target_commit, "result_class": "candidate_structure" if "candidate" in statuses else "accepted_semantics"}

    def rebuild_semantic_index(self, arguments):
        repository_id = arguments["repository_id"]; target_commit = arguments["target_commit"]
        return self.store.semantic_term_rebuild(repository_id, target_commit, arguments.get("include_statuses")) | {"repository_id": repository_id, "target_commit": target_commit}

    def get_nodes(self, arguments):
        if not arguments.get("repository_id") or not arguments.get("target_commit") or "node_ids" not in arguments:
            raise ValidationError("missing required node_batch_get parameters")
        c = {"repository_id": arguments["repository_id"], "target_commit": arguments["target_commit"]}
        rows = self.store.nodes(c, arguments["node_ids"], arguments.get("file_path")); found = {row["node_id"] for row in rows}
        return {"nodes": rows, "missing_node_ids": [item for item in arguments["node_ids"] if item not in found], "repository_id": c["repository_id"], "target_commit": c["target_commit"]}

    def get_evidence(self, arguments):
        if not arguments.get("repository_id") or not arguments.get("target_commit") or "evidence_ids" not in arguments:
            raise ValidationError("missing required evidence_batch_get parameters")
        c = {"repository_id": arguments["repository_id"], "target_commit": arguments["target_commit"]}
        rows = self.store.evidence(c, arguments["evidence_ids"]); found = {row["evidence_id"] for row in rows}
        if not arguments.get("include_snippet"):
            for row in rows: row.pop("snippet", None)
        return {"evidence": rows, "missing_evidence_ids": [item for item in arguments["evidence_ids"] if item not in found], "repository_id": c["repository_id"], "target_commit": c["target_commit"]}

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
        graph=self.store.graph(c,starts,direction,depth,edge_types,node_budget,edge_budget,stop_sub_kinds)
        nodes,edges=graph["nodes"],graph["edges"]
        ids=[node["node_id"] for node in nodes]
        semantics_for_evidence=self.store.semantics(c,ids) if "evidence" in include or "node_semantics" in include else []
        semantics=semantics_for_evidence if "node_semantics" in include else []
        evidence_ids=[]
        for item in nodes+edges+semantics_for_evidence:
            for ref in item.get("evidence_refs",[]):
                if ref not in evidence_ids:evidence_ids.append(ref)
        evidence=self.store.evidence(c,evidence_ids) if "evidence" in include else []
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
        return {**graph,"repository_id":repository_id,"target_commit":target_commit}
