from ..validators import (
    context, validate_business_candidates, validate_business_contexts,
    validate_business_coverage, validate_business_directory, validate_business_mapping, ValidationError,
)
from ..entities import BusinessConceptRecord, BusinessContextRecord, BusinessCoverageRecord, BusinessDomainRecord, BusinessMappingRecord, BusinessScopeRecord
from . import Handler
from ..execution_context import build_execution_context, query_response


class BusinessRecordsHandler(Handler):
    @staticmethod
    def _context(arguments):
        return {"repository_id": arguments.get("repository_id"), "target_commit": arguments.get("target_commit")}

    def get_directory(self, arguments):
        c = self._context(arguments); context(c)
        snapshot = self.store.resolve_published_snapshot(c["repository_id"], c["target_commit"], arguments.get("snapshot_id"))
        execution = build_execution_context(repository_id=c["repository_id"], source_revision=c["target_commit"], snapshot_id=snapshot["snapshot_id"], config_version=snapshot.get("config_version") or "legacy-config")
        directory = self.store.business_directory(execution.query_context)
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
        return query_response({**directory, "repository_id": c["repository_id"], "target_commit": c["target_commit"]}, execution)

    def list_contexts(self, arguments):
        c = self._context(arguments); context(c)
        snapshot = self.store.resolve_published_snapshot(c["repository_id"], c["target_commit"], arguments.get("snapshot_id"))
        execution = build_execution_context(repository_id=c["repository_id"], source_revision=c["target_commit"], snapshot_id=snapshot["snapshot_id"], config_version=snapshot.get("config_version") or "legacy-config")
        contexts = self.store.query_business_contexts(execution.query_context, arguments.get("scope_id"), arguments.get("domain_id"), arguments.get("concept_id"))
        return query_response({"contexts": contexts, "repository_id": c["repository_id"], "target_commit": c["target_commit"]}, execution)

    def list_mappings(self, arguments):
        c = self._context(arguments); context(c)
        snapshot = self.store.resolve_published_snapshot(c["repository_id"], c["target_commit"], arguments.get("snapshot_id"))
        execution = build_execution_context(repository_id=c["repository_id"], source_revision=c["target_commit"], snapshot_id=snapshot["snapshot_id"], config_version=snapshot.get("config_version") or "legacy-config")
        selected = self.store.business_contexts_filtered(execution.query_context, concept_id=None)
        if not any(item["context_id"] == arguments["context_id"] for item in selected):
            if self.store.business_context_exists_outside_context(execution.query_context, arguments["context_id"]):
                return query_response({"status": "stale_or_scope_mismatch", "mappings": [], "repository_id": c["repository_id"], "target_commit": c["target_commit"]}, execution)
        statuses = ("accepted", "candidate") if arguments.get("include_candidates") else ("accepted",)
        mappings = self.store.query_business_mappings(execution.query_context, arguments["context_id"], arguments.get("mapping_ids"), arguments.get("document_type"), statuses)
        for mapping in mappings:
            mapping["nodes"] = [item["node_id"] if isinstance(item, dict) else item for item in mapping.get("nodes", [])]
            mapping["edges"] = [item["edge_id"] if isinstance(item, dict) else item for item in mapping.get("edges", [])]
        payload = {"mappings": [m for m in mappings if m.get("status") == "accepted"], "repository_id": c["repository_id"], "target_commit": c["target_commit"]}
        if arguments.get("include_candidates"):
            payload["candidate_structure"] = [m for m in mappings if m.get("status") == "candidate"]
        return query_response(payload, execution)

    def mapping_search(self, arguments):
        c=self._context(arguments); context(c)
        snapshot=self.store.resolve_published_snapshot(c["repository_id"],c["target_commit"],arguments.get("snapshot_id"))
        execution=build_execution_context(repository_id=c["repository_id"],source_revision=c["target_commit"],snapshot_id=snapshot["snapshot_id"],config_version=snapshot.get("config_version"))
        include_candidates=bool(arguments.get("include_candidates"))
        statuses=arguments.get("statuses") or (("candidate","accepted") if include_candidates else ("accepted",))
        mappings=self.store.query_business_mappings_by_status(execution.query_context,arguments.get("context_id"),arguments.get("mapping_ids"),statuses,arguments.get("accepted_only",not include_candidates))
        return query_response({"mappings":mappings,"repository_id":c["repository_id"],"target_commit":c["target_commit"]},execution)

    def mapping_get(self, arguments):
        arguments=dict(arguments); arguments.setdefault("mapping_ids",[arguments.get("mapping_id")])
        if not arguments["mapping_ids"][0]: raise ValidationError("mapping_id is required")
        result=self.mapping_search(arguments); result["mapping"]=result["mappings"][0] if result["mappings"] else None; result.pop("mappings",None); return result

    def mapping_expand(self, arguments):
        result=self.mapping_get(arguments); mapping=result.get("mapping")
        if mapping is not None: mapping["steps"]=mapping.get("steps",[])[:arguments.get("max_steps",100)]
        return result

    def mapping_reverse(self, arguments):
        c=self._context(arguments); context(c)
        mappings=self.store.query_business_mappings_by_status(c,statuses=("accepted",))
        node_id,edge_id=arguments.get("node_id"),arguments.get("edge_id")
        selected=[m for m in mappings if any((item.get("node_id") if isinstance(item,dict) else item)==node_id for item in m.get("nodes",[])) or any((item.get("edge_id") if isinstance(item,dict) else item)==edge_id for item in m.get("edges",[]))]
        return {"mappings":selected,"repository_id":c["repository_id"],"target_commit":c["target_commit"],"truncated":False}

    def mapping_confirm(self, arguments):
        c=self._context(arguments); context(c)
        evidence=set(arguments.get("evidence_refs") or [])
        missing=evidence-set(self.store.evidence_ids(c))
        if missing: raise ValidationError("evidence_refs must exist","not_found",{"missing":sorted(missing)})
        return self.store.confirm_business_mapping(arguments.get("mapping_id"),arguments.get("expected_version"),arguments.get("status"),arguments.get("actor"),sorted(evidence),arguments.get("reason"))

    def validate_candidates(self, arguments):
        c = arguments["context"]; context(c)
        validate_business_candidates(arguments["candidates"], c, self.store.evidence_ids(c))
        return {"valid": True, "candidate_count": len(arguments["candidates"]), "unresolved": []}

    def upsert_directory(self, arguments):
        c = arguments["context"]; context(c)
        if arguments.get("snapshot_id"):
            c = {**c, "snapshot_id": arguments["snapshot_id"]}
        directory = {key: [self._directory_defaults(key, item) for item in arguments[key]] for key in ("scopes", "domains", "concepts")}
        validate_business_directory(directory, c, self.store.evidence_ids(c))
        return self._write_idempotently(
            "business_directory_batch_upsert", c, arguments, arguments.get("idempotency_key"),
            lambda: (self.store.save_business_directory(tuple(BusinessScopeRecord.from_record(item) for item in directory["scopes"]), tuple(BusinessDomainRecord.from_record(item) for item in directory["domains"]), tuple(BusinessConceptRecord.from_record(item) for item in directory["concepts"]), c.get("snapshot_id")) or {
                "committed": True,
                "scope_ids": [item["scope_id"] for item in directory["scopes"]],
                "domain_ids": [item["domain_id"] for item in directory["domains"]],
                "concept_ids": [item["concept_id"] for item in directory["concepts"]],
            }),
        )

    @staticmethod
    def _directory_defaults(kind, item):
        result = dict(item)
        result.setdefault("display_name", result.get("name", ""))
        result.setdefault("description", result.get("summary", ""))
        if kind == "concepts":
            result.setdefault("concept", result.get("normalized_name", result.get("name", "")))
            result.setdefault("type", "flow")
            result.setdefault("aliases", [])
            result.setdefault("entry_rules", [])
        return result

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
