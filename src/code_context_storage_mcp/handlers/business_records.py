from ..validators import (
    context, validate_business_candidates, validate_business_contexts,
    validate_business_coverage, validate_business_directory, validate_business_mapping,
)
from ..entities import BusinessConceptRecord, BusinessContextRecord, BusinessCoverageRecord, BusinessDomainRecord, BusinessMappingRecord, BusinessScopeRecord
from . import Handler


class BusinessRecordsHandler(Handler):
    @staticmethod
    def _context(arguments):
        return {"repository_id": arguments.get("repository_id"), "target_commit": arguments.get("target_commit")}

    def get_directory(self, arguments):
        c = self._context(arguments); context(c)
        directory = self.store.business_directory(c)
        if arguments.get("scope_id"):
            directory["scopes"] = [item for item in directory["scopes"] if item["scope_id"] == arguments["scope_id"]]
        scope_ids = {item["scope_id"] for item in directory["scopes"]}
        if arguments.get("domain_id"):
            directory["domains"] = [item for item in directory["domains"] if item["domain_id"] == arguments["domain_id"]]
        directory["domains"] = [item for item in directory["domains"] if item["scope_id"] in scope_ids]
        domain_ids = {item["domain_id"] for item in directory["domains"]}
        if arguments.get("concept_id"):
            directory["concepts"] = [item for item in directory["concepts"] if item["concept_id"] == arguments["concept_id"]]
        directory["concepts"] = [item for item in directory["concepts"] if item["domain_id"] in domain_ids]
        return {**directory, "repository_id": c["repository_id"], "target_commit": c["target_commit"]}

    def list_contexts(self, arguments):
        c = self._context(arguments); context(c)
        contexts = self.store.business_contexts_filtered(c, arguments.get("scope_id"), arguments.get("domain_id"), arguments.get("concept_id"))
        return {"contexts": contexts, "repository_id": c["repository_id"], "target_commit": c["target_commit"]}

    def list_mappings(self, arguments):
        c = self._context(arguments); context(c)
        mappings = self.store.business_mappings(c, arguments.get("mapping_ids"))
        mappings = [item for item in mappings if item["context_id"] == arguments["context_id"] and (not arguments.get("document_type") or item["document_type"] == arguments["document_type"])]
        for mapping in mappings:
            mapping["nodes"] = [item["node_id"] if isinstance(item, dict) else item for item in mapping.get("nodes", [])]
            mapping["edges"] = [item["edge_id"] if isinstance(item, dict) else item for item in mapping.get("edges", [])]
        return {"mappings": mappings, "repository_id": c["repository_id"], "target_commit": c["target_commit"]}

    def validate_candidates(self, arguments):
        c = arguments["context"]; context(c)
        validate_business_candidates(arguments["candidates"], c, self.store.evidence_ids(c))
        return {"valid": True, "candidate_count": len(arguments["candidates"]), "unresolved": []}

    def upsert_directory(self, arguments):
        c = arguments["context"]; context(c)
        directory = {key: arguments[key] for key in ("scopes", "domains", "concepts")}
        validate_business_directory(directory, c, self.store.evidence_ids(c))
        return self._write_idempotently(
            "business_directory_batch_upsert", c, arguments, arguments.get("idempotency_key"),
            lambda: (self.store.save_business_directory(tuple(BusinessScopeRecord.from_record(item) for item in directory["scopes"]), tuple(BusinessDomainRecord.from_record(item) for item in directory["domains"]), tuple(BusinessConceptRecord.from_record(item) for item in directory["concepts"])) or {
                "committed": True,
                "scope_ids": [item["scope_id"] for item in directory["scopes"]],
                "domain_ids": [item["domain_id"] for item in directory["domains"]],
                "concept_ids": [item["concept_id"] for item in directory["concepts"]],
            }),
        )

    def upsert_contexts(self, arguments):
        c = arguments["context"]; context(c); directory = self.store.business_directory(c)
        concept_ids = {item["concept_id"] for item in directory["concepts"]}
        node_ids = {item["node_id"] for item in self.store.nodes(c)}
        validate_business_contexts(arguments["contexts"], c, concept_ids, node_ids, self.store.evidence_ids(c))
        return self._write_idempotently(
            "business_contexts_batch_upsert", c, arguments, arguments.get("idempotency_key"),
            lambda: (self.store.save_business_contexts(tuple(BusinessContextRecord.from_record(item) for item in arguments["contexts"])) or {
                "committed": True, "context_ids": [item["context_id"] for item in arguments["contexts"]]
            }),
        )

    def _validated_mappings(self, arguments):
        c = arguments["context"]; context(c); directory = self.store.business_directory(c)
        contexts = self.store.business_contexts(c); node_ids = {item["node_id"] for item in self.store.nodes(c)}
        for mapping in arguments["mappings"]:
            validate_business_mapping(mapping, c, directory, contexts, node_ids, self.store.edge_ids(c), self.store.evidence_ids(c))
        return c

    def validate_mappings(self, arguments):
        self._validated_mappings(arguments)
        return {"valid": True, "mapping_ids": [item["mapping_id"] for item in arguments["mappings"]], "errors": []}

    def upsert_mappings(self, arguments):
        c = self._validated_mappings(arguments)
        return self._write_idempotently(
            "business_mappings_batch_upsert", c, arguments, arguments.get("idempotency_key"),
            lambda: ([self.store.save_business_mapping(BusinessMappingRecord.from_record(item)) for item in arguments["mappings"]] and {
                "committed": True, "mapping_ids": [item["mapping_id"] for item in arguments["mappings"]]
            }),
        )

    def record_coverage(self, arguments):
        c = arguments["context"]; context(c); validate_business_coverage(arguments["coverage"], c)
        return self._write_idempotently(
            "business_coverage_record", c, arguments, arguments.get("idempotency_key"),
            lambda: (self.store.save_business_coverage(BusinessCoverageRecord.from_record(arguments["coverage"])) and {
                "coverage_id": arguments["coverage"]["coverage_id"], "status": "recorded"
            }),
        )
