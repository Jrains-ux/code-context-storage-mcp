from ..services.semantic_index import SemanticIndex
from ..entities import EdgeRecord, EvidenceRecord, NodeRecord, SemanticRecord
from ..validators import context, validate_edge, validate_evidence, validate_node, validate_semantic, ValidationError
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
        refs = {ref for node in nodes for ref in node["evidence_refs"]}
        missing = refs - {item["evidence_id"] for item in evidence}
        if missing: raise ValidationError("evidence_refs must be closed", details={"missing": sorted(missing)})
        return {"valid": True, "node_count": len(nodes), "evidence_count": len(evidence), "errors": [], "warnings": []}

    def commit_facts(self, arguments):
        result = self.validate_facts(arguments)
        c = arguments["context"]
        written = self._write_idempotently(
            "code_facts_commit", c, arguments, arguments.get("idempotency_key"),
            lambda: (self.store.save_code_facts(tuple(NodeRecord.from_record(item) for item in arguments.get("nodes", [])), tuple(EvidenceRecord.from_record(item) for item in arguments.get("evidence", []))) or {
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
        return {"valid": True, "accepted_edge_ids": [item["edge_id"] for item in arguments["edges"]], "rejected": []}

    def upsert_edges(self, arguments):
        self.validate_edges(arguments); c = arguments["context"]
        return self._write_idempotently(
            "edge_batch_upsert", c, arguments, arguments.get("idempotency_key"),
            lambda: (self.store.save_edges(tuple(EdgeRecord.from_record(item) for item in arguments["edges"])) or {
                "committed": True, "edge_ids": [item["edge_id"] for item in arguments["edges"]], "rejected": []
            }),
        )

    def validate_semantics(self, arguments):
        c = arguments["context"]; context(c); ids = {item["node_id"] for item in self.store.nodes(c)}
        for item in arguments["semantics"]: validate_semantic(item, c, ids)
        return {"valid": True, "accepted_semantic_ids": [item["semantic_id"] for item in arguments["semantics"]], "errors": []}

    def upsert_semantics(self, arguments):
        self.validate_semantics(arguments); c = arguments["context"]
        return self._write_idempotently(
            "node_semantic_batch_upsert", c, arguments, arguments.get("idempotency_key"),
            lambda: (self.store.save_semantics(tuple(SemanticRecord.from_record(item) for item in arguments["semantics"])) or {
                "committed": True,
                "semantic_ids": [item["semantic_id"] for item in arguments["semantics"]],
                "fts": self.index.rebuild(c["repository_id"], c["target_commit"]),
            }),
        )
