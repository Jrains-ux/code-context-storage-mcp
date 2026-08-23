from ..services.semantic_index import SemanticIndex
from ..entities import EdgeRecord, EvidenceRecord, NodeRecord, SemanticRecord
from ..validators import context, validate_edge, validate_evidence, validate_evidence_refs, validate_node, validate_semantic, validate_semantic_confirmation, ValidationError
from . import Handler


class CodeFactsHandler(Handler):
    def __init__(self, store):
        super().__init__(store)
        self.index = SemanticIndex(store)

    def validate_facts(self, arguments):
        c = arguments["context"]; context(c)
        nodes = arguments.get("nodes", []); evidence = arguments.get("evidence", [])
        for item in evidence: validate_evidence(item, c)
        for item in nodes: validate_node(item, c)
        evidence_by_id = {item["evidence_id"]: item for item in evidence}
        for node in nodes: validate_evidence_refs(node["evidence_refs"], evidence_by_id, c)
        return {"valid": True, "node_count": len(nodes), "evidence_count": len(evidence), "errors": [], "warnings": []}

    def commit_facts(self, arguments):
        result = self.validate_facts(arguments)
        c = arguments["context"]
        written = self._write_idempotently(
            "code_facts_commit", c, arguments, arguments.get("idempotency_key"),
            lambda: (self.store.save_code_facts(tuple(NodeRecord.from_record(item) for item in arguments.get("nodes", [])), tuple(EvidenceRecord.from_record(item) for item in arguments.get("evidence", [])), c.get("snapshot_id")) or {
                "committed": True,
                "node_ids": [item["node_id"] for item in arguments.get("nodes", [])],
                "evidence_ids": [item["evidence_id"] for item in arguments.get("evidence", [])],
            }),
        )
        return written

    commit = commit_facts

    def validate_edges(self, arguments):
        c = arguments["context"]; context(c); node_kinds = self.store.node_kind_map(c)
        for item in arguments["edges"]: validate_edge(item, c, node_kinds)
        evidence_by_id = {item["evidence_id"]: item for item in arguments.get("evidence", [])}
        evidence_by_id.update({item["evidence_id"]: item for item in self.store.evidence(c, [ref for edge in arguments["edges"] for ref in edge["evidence_refs"]])})
        for item in arguments["edges"]: validate_evidence_refs(item["evidence_refs"], evidence_by_id, c)
        return {"valid": True, "accepted_edge_ids": [item["edge_id"] for item in arguments["edges"]], "rejected": []}

    def upsert_edges(self, arguments):
        self.validate_edges(arguments); c = arguments["context"]
        return self._write_idempotently(
            "edge_batch_upsert", c, arguments, arguments.get("idempotency_key"),
            lambda: (self.store.save_edges(tuple(EdgeRecord.from_record(item) for item in arguments["edges"]), c.get("snapshot_id")) or {
                "committed": True, "edge_ids": [item["edge_id"] for item in arguments["edges"]], "rejected": []
            }),
        )

    def validate_semantics(self, arguments):
        c = arguments["context"]; context(c); ids = {item["node_id"] for item in self.store.nodes(c)}
        for item in arguments["semantics"]: validate_semantic(item, c, ids)
        evidence_by_id = {item["evidence_id"]: item for item in arguments.get("evidence", [])}
        evidence_by_id.update({item["evidence_id"]: item for item in self.store.evidence(c, [ref for semantic in arguments["semantics"] for ref in semantic["evidence_refs"]])})
        for semantic in arguments["semantics"]:
            for term in semantic["business_terms"]:
                evidence_by_id.update({item["evidence_id"]: item for item in self.store.evidence(c, term["evidence_refs"])})
        for item in arguments["semantics"]:
            validate_evidence_refs(item["evidence_refs"], evidence_by_id, c)
            for term in item["business_terms"]: validate_evidence_refs(term["evidence_refs"], evidence_by_id, c, "business_terms.evidence_refs")
        return {"valid": True, "accepted_semantic_ids": [item["semantic_id"] for item in arguments["semantics"]], "errors": []}

    def upsert_semantics(self, arguments):
        self.validate_semantics(arguments); c = arguments["context"]
        return self._write_idempotently(
            "node_semantic_batch_upsert", c, arguments, arguments.get("idempotency_key"),
            lambda: (self.store.save_semantics(tuple(SemanticRecord.from_record(item) for item in arguments["semantics"]), c.get("snapshot_id")) or {
                "committed": True,
                "semantic_ids": [item["semantic_id"] for item in arguments["semantics"]],
                "fts": self.index.rebuild(c["repository_id"], c["target_commit"]),
            }),
        )

    def confirm_semantics(self, arguments):
        c = arguments["context"]; context(c)
        current = self.store.semantic_by_id(c, arguments["semantic_id"])
        evidence_by_id = {item["evidence_id"]: item for item in self.store.evidence(c, current["evidence_refs"])}
        validate_semantic_confirmation(arguments, current, evidence_by_id, c)
        return self.store.confirm_semantic(c, arguments["semantic_id"], arguments["confirmed_by"], arguments["expected_version"])
