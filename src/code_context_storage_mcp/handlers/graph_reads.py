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
        statuses = arguments.get("include_statuses", ["candidate", "accepted"])
        if not isinstance(statuses, list) or not statuses or any(status not in {"candidate", "accepted"} for status in statuses):
            raise ValidationError("include_statuses must contain candidate or accepted")
        matches = self.store.semantic_terms({"repository_id": repository_id, "target_commit": target_commit}, terms, arguments.get("concept_id"), arguments.get("node_ids"), statuses, limit)
        matched_terms = {item["query_term"] for item in matches}
        return {"matches": matches, "unmatched_terms": [term for term in terms if term not in matched_terms], "truncated": len(matches) >= limit, "repository_id": repository_id, "target_commit": target_commit}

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
        c = {"repository_id": arguments["repository_id"], "target_commit": arguments["target_commit"]}
        nodes, edges, truncated = self.store.graph(c, arguments["start_node_ids"], arguments.get("direction", "out"), arguments.get("depth", 1), arguments.get("edge_types"), arguments.get("node_budget", 100), arguments.get("edge_budget", 200))
        ids = [node["node_id"] for node in nodes]
        semantics = self.store.semantics(c, ids) if "node_semantics" in arguments.get("include", []) else []
        evidence_ids = {ref for node in nodes for ref in node.get("evidence_refs", [])}
        evidence = self.store.evidence(c, list(evidence_ids)) if "evidence" in arguments.get("include", []) else []
        return {"nodes": nodes, "edges": edges, "node_semantics": semantics, "evidence": evidence, "truncated": truncated, "repository_id": c["repository_id"], "target_commit": c["target_commit"]}
