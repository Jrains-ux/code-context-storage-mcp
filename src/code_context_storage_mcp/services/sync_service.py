from typing import TypedDict
import hashlib
import json
from pathlib import Path
from ..validators import ValidationError


class ImpactClosure(TypedDict):
    files: list[str]
    previous_files: list[str]
    node_ids: list[str]
    edge_ids: list[str]
    semantic_ids: list[str]
    evidence_ids: list[str]
    mapping_ids: list[str]
    unresolved: list[dict[str, str]]
    truncated: bool


class SyncService:
    """Business-level sync calculations used by the MCP adapter."""

    def __init__(self, store):
        self.store = store
        self._adapter = None

    def _handler(self):
        if self._adapter is None:
            from ..handlers import Handler
            from ..handlers.sync import SyncHandler
            adapter = object.__new__(SyncHandler)
            Handler.__init__(adapter, self.store)
            adapter.service = self
            self._adapter = adapter
        return self._adapter

    def update(self, arguments):
        return self._handler().update(arguments)

    def ingest(self, arguments):
        """Bootstrap a read-only repository into a validated file manifest.

        Parsing is intentionally outside the storage boundary. This public entry
        creates the control-plane run and file artifacts; richer node/edge
        artifacts can be supplied later through the same manifest contract.
        """
        context = arguments.get("context")
        if not isinstance(context, dict) or not context.get("repository_id"):
            raise ValidationError("context.repository_id is required", "CONTEXT_REQUIRED")
        path = Path(arguments.get("repository_path", ""))
        if not path.is_dir():
            raise ValidationError("repository_path must be an existing directory", "REPOSITORY_NOT_FOUND")
        operation_id = arguments.get("operation_id")
        config_version = arguments.get("config_version")
        scope = arguments.get("scope")
        if not operation_id or not config_version or not isinstance(scope, dict):
            raise ValidationError("operation_id, scope and config_version are required", "VALIDATION_ERROR")
        from ..adapters.repository_scanner import RepositoryScanner
        from ..adapters.artifact_parser import ArtifactParser
        scan = RepositoryScanner().scan(str(path), scope)
        files = [path / item["path"] for item in scan["files"]]
        target = arguments.get("target_commit") or scan["source_revision"]
        digest = hashlib.sha256(target.encode())
        if context.get("target_commit") not in (None, target):
            raise ValidationError("target_commit must match context", "VERSION_MISMATCH")
        context = {"repository_id": context["repository_id"], "target_commit": target}
        existing = self.store.sync_operation_for_context(operation_id, context)
        if existing:
            return {"operation_id": operation_id, "repository_id": context["repository_id"], "target_commit": target,
                    "run_id": "run-" + operation_id, "manifest_id": "manifest-" + operation_id,
                    "status": existing["status"], "idempotent_replay": True}
        self.store.create_sync_operation({"operation_id": operation_id, "repository_id": context["repository_id"],
            "baseline_commit": "bootstrap", "target_commit": target, "scope": scope,
            "config_version": config_version, "changes": []})
        run = self.store.create_analysis_run(operation_id, {"run_id": "run-" + operation_id,
            "repository_id": context["repository_id"], "baseline_commit": "bootstrap", "target_commit": target,
            "scope": scope, "config_version": config_version, "status": "pending", "phase": "scanning",
            "progress": {"files": {"required": len(files), "completed": 0, "failed": 0}}})
        injection = arguments.get("failure_injection") or {}
        if injection:
            stage = injection.get("stage", injection.get("inject_at"))
            if stage not in {"parser", "storage", "git", "publish"}:
                raise ValidationError("failure_injection.stage is invalid", "FAILURE_INJECTED")
            checkpoint_id = "checkpoint-" + operation_id + "-" + str(stage)
            progress = {"files": {"required": len(files), "completed": 0, "failed": 1}}
            self.store.update_analysis_run(run["run_id"], "running", stage, progress, checkpoint_id=checkpoint_id)
            self.store.update_analysis_run(run["run_id"], "failed", stage, progress,
                {"code": "FAILURE_INJECTED", "stage": stage, "retryable": stage != "git"}, checkpoint_id=checkpoint_id)
            import datetime
            now = datetime.datetime.now(datetime.timezone.utc)
            checkpoint = {
                "checkpoint_id": checkpoint_id,
                "manifest_id": "manifest-" + operation_id,
                "source_snapshot_id": "",
                "target_staging_snapshot_id": "",
                "completed_phase": "validated",
                "completed_object_ids": [],
                "reference_matrix_digest": hashlib.sha256((operation_id + ":reference-matrix").encode()).hexdigest(),
                "payload_digest": hashlib.sha256(json.dumps(arguments, sort_keys=True, separators=(",", ":")).encode()).hexdigest(),
                "lease_owner": "failure-injection",
                "lease_expires_at": (now - datetime.timedelta(seconds=1)).isoformat(),
                "created_at": now.isoformat(),
            }
            self.store.save_checkpoint(run["run_id"], checkpoint)
            self.store.update_sync_status(operation_id, "failed", {"code": "FAILURE_INJECTED", "stage": stage, "checkpoint_id": checkpoint_id, "retryable": stage != "git"})
            return {"operation_id": operation_id, "repository_id": context["repository_id"], "target_commit": target,
                    "run_id": run["run_id"], "status": "failed", "checkpoint_id": checkpoint_id,
                    "error": {"code": "FAILURE_INJECTED", "stage": stage, "retryable": stage != "git"}}
        items = [{"artifact_id": "file-" + hashlib.sha256(p.relative_to(path).as_posix().encode()).hexdigest()[:16],
                  "artifact_type": "file", "object_id": p.relative_to(path).as_posix(),
                  "file_path": p.relative_to(path).as_posix(), "status": "completed", "source_revision": target}
                 for p in files]
        manifest_id = "manifest-" + operation_id
        supplied = arguments.get("artifacts") or ArtifactParser().parse(path, scan["files"], context["repository_id"], target)
        artifact_items = []
        for artifact_type, key in (("node", "nodes"), ("edge", "edges"), ("semantic", "node_semantics"), ("evidence", "evidence")):
            for index, item in enumerate(supplied.get(key, []), 1):
                if not isinstance(item, dict):
                    raise ValidationError(f"{key}[{index}] must be an object", "ARTIFACT_SCHEMA_INVALID")
                for version_key in ("repository_id", "target_commit", "source_revision"):
                    actual = item.get(version_key)
                    if actual is not None and actual not in {context["repository_id"], target}:
                        raise ValidationError(f"{key}[{index}].{version_key} does not match ingest context", "ARTIFACT_VERSION_MISMATCH")
                if item.get("snapshot_id") not in (None, "", "staging"):
                    raise ValidationError(f"{key}[{index}].snapshot_id must be assigned by staging", "ARTIFACT_VERSION_MISMATCH")
                object_id = item.get({"node": "node_id", "edge": "edge_id", "semantic": "semantic_id", "evidence": "evidence_id"}[artifact_type])
                if not object_id:
                    raise ValidationError(f"{key}[{index}] requires an identifier", "ARTIFACT_SCHEMA_INVALID")
                artifact_items.append({"artifact_id": f"{artifact_type}-{object_id}", "artifact_type": artifact_type,
                    "object_id": object_id, "file_path": item.get("file_path"), "status": "completed",
                    "source_revision": target})
        counts = {"files": len(items),
                  "nodes": len({item.get("node_id") for item in supplied.get("nodes", [])}),
                  "edges": len({item.get("edge_id") for item in supplied.get("edges", [])}),
                  "semantics": len({item.get("semantic_id") for item in supplied.get("node_semantics", [])}),
                  "evidence": len({item.get("evidence_id") for item in supplied.get("evidence", [])})}
        manifest = {"manifest_id": manifest_id, "run_id": run["run_id"], "repository_id": context["repository_id"],
            "target_commit": target, "scope": scope, "config_version": config_version,
            "parser_version": "file-scan-v1", "status": "completed", "artifact_counts": {"files": len(items)},
            "coverage": {"files": 1.0}, "truncation": {"truncated": False}, "validation_errors": [],
            "manifest_hash": digest.hexdigest()}
        manifest["artifact_counts"] = counts
        self.store.create_artifact_manifest(manifest, items + artifact_items)
        staging = self.store.create_staging_snapshot(self.store.sync_operation(operation_id), {
            "manifest_id": manifest_id, "artifact_hash": digest.hexdigest()})
        snapshot_id = staging["snapshot_id"]
        nodes = [{**item, "target_commit": target, "snapshot_id": snapshot_id} for item in supplied.get("nodes", [])]
        evidence = [{**item, "source_revision": target, "snapshot_id": snapshot_id} for item in supplied.get("evidence", [])]
        edges = [{"semantics": {}, "evidence_level": "static", "is_heuristic": False, **item, "target_commit": target, "snapshot_id": snapshot_id} for item in supplied.get("edges", [])]
        semantics = [{"business_terms": [], **item, "target_commit": target, "snapshot_id": snapshot_id} for item in supplied.get("node_semantics", [])]
        if nodes or evidence: self.store.atomic_facts(nodes, evidence, snapshot_id)
        if edges: self.store.atomic_edges(edges, snapshot_id)
        if semantics: self.store.atomic_semantics(semantics, snapshot_id)
        if semantics: self.store.semantic_term_rebuild(context["repository_id"], target, snapshot_id=snapshot_id)
        self.store.update_analysis_run(run["run_id"], "running", "validating", {"files": {"required": len(files), "completed": len(files), "failed": 0}})
        self.store.update_analysis_run(run["run_id"], "completed", "completed", {"files": {"required": len(files), "completed": len(files), "failed": 0}})
        self.store.update_sync_status(operation_id, "completed")
        return {"operation_id": operation_id, "repository_id": context["repository_id"], "target_commit": target,
                "run_id": run["run_id"], "manifest_id": manifest_id, "snapshot_id": snapshot_id,
                "status": "staging", "analysis_run": self.store.analysis_run(run["run_id"]),
                "base_commit": None, "content_revision": target, "file_count": len(files), "truncated": False}

    def _project_business_candidates(self, context, snapshot_id, nodes, edges, evidence):
        """Create traceable, explicitly-candidate business projections from parser facts.

        This is deliberately structural: it never claims that a method name is a
        confirmed business meaning. Reviewers can confirm or reject the candidates
        through the normal mapping state machine.
        """
        if not nodes:
            return {"candidate_count": 0, "reason": "no_parser_nodes"}
        repository_id, target = context["repository_id"], context["target_commit"]
        prefix = hashlib.sha256(repository_id.encode()).hexdigest()[:10]
        scope_id, domain_id, concept_id = f"scope-{prefix}", f"domain-{prefix}-code", f"concept-{prefix}-behavior"
        evidence_by_node = {node.get("node_id"): list(node.get("evidence_refs", [])) for node in nodes}
        all_evidence = sorted({item for values in evidence_by_node.values() for item in values})
        common = {"repository_id": repository_id, "target_commit": target, "snapshot_id": snapshot_id, "status": "candidate", "source": "parser_structural_projection", "evidence_refs": all_evidence}
        self.store.atomic_business_directory({
            "scopes": [{**common, "scope_id": scope_id, "name": "Code behavior", "summary": "Structural parser projection; requires business review", "display_name": "Code behavior", "description": "Generated from parser artifacts"}],
            "domains": [{**common, "domain_id": domain_id, "scope_id": scope_id, "name": "Application code", "summary": "Application code behavior", "display_name": "Application code", "description": "Generated from parser artifacts"}],
            "concepts": [{**common, "concept_id": concept_id, "domain_id": domain_id, "name": "Parsed behavior", "normalized_name": "parsed behavior", "concept": "parsed behavior", "summary": "Unconfirmed structural behavior candidate", "display_name": "Parsed behavior", "type": "behavior", "aliases": ["code behavior"], "entry_rules": [{"rule_type": "node_kind", "value": "Behavior"}]}],
        }, snapshot_id)
        contexts=[]; mappings=[]
        edge_by_node={}
        for edge in edges:
            edge_by_node.setdefault(edge.get("from_node_id"), []).append(edge.get("edge_id"))
            edge_by_node.setdefault(edge.get("to_node_id"), []).append(edge.get("edge_id"))
        for node in nodes:
            node_id=node["node_id"]; context_id=f"context-{prefix}-{hashlib.sha256(node_id.encode()).hexdigest()[:12]}"; mapping_id=f"mapping-{prefix}-{hashlib.sha256((node_id+target).encode()).hexdigest()[:12]}"; refs=evidence_by_node.get(node_id) or all_evidence
            if not refs: continue
            contexts.append({**common,"context_id":context_id,"concept_id":concept_id,"name":node.get("qualified_name") or node.get("name") or node_id,"summary":"Structural parser candidate; business semantics unconfirmed","trigger_node_ids":[node_id]})
            step={"step_id":"structural-1","order":1,"step_type":"action","summary":node.get("qualified_name") or node.get("name") or node_id,"node_ids":[node_id],"edge_ids":sorted(set(edge_by_node.get(node_id,[]))),"depends_on":[],"evidence_refs":refs,"source_read_refs":[f"parser:{node.get('file_path','')}"]}
            mappings.append({**common,"mapping_id":mapping_id,"biz_id":mapping_id,"scope_id":scope_id,"domain_id":domain_id,"concept_id":concept_id,"context_id":context_id,"document_type":"flow","title":node.get("qualified_name") or node.get("name") or node_id,"requirement":"Unconfirmed parser-derived behavior","summary":"Structural candidate mapping; review required","preconditions":[],"trigger":{"type":"parser_node","evidence_refs":refs},"state_changes":[],"data_changes":[],"side_effects":[],"nodes":[{"node_id":node_id,"step_ids":["structural-1"]}],"edges":[{"edge_id":edge_id,"step_ids":["structural-1"]} for edge_id in sorted(set(edge_by_node.get(node_id,[])))],"evidence_refs":refs,"status":"candidate","decision_status":"candidate","source":"parser_structural_projection","created_at":"1970-01-01T00:00:00Z","updated_at":"1970-01-01T00:00:00Z","steps":[step],"confidence":0.0})
        self.store.atomic_business_contexts(contexts)
        if mappings: self.store.atomic_business_mappings(mappings)
        self.store.rebuild_business_fts({**context,"snapshot_id":snapshot_id})
        return {"candidate_count":len(mappings),"context_count":len(contexts),"snapshot_id":snapshot_id}

    def check_coverage(self, arguments):
        return self._handler().check_coverage(arguments)

    def publish(self, arguments):
        return self._handler().publish(arguments)

    def job(self, arguments):
        return self._handler().job(arguments)

    def status(self, arguments):
        return self._handler().status(arguments)

    def stale_event(self, arguments):
        context = dict(arguments.get("context") or {})
        # Accept canonical top-level scope fields for diagnostics too.
        for key in ("repository_id", "target_commit", "snapshot_id"):
            if key in arguments and key not in context:
                context[key] = arguments[key]
        operation_id = arguments.get("operation_id")
        if not operation_id or not context.get("repository_id"):
            raise ValidationError("operation_id and context.repository_id are required", "CONTEXT_REQUIRED")
        operation = self.store.sync_operation_for_context(operation_id, context)
        if not operation:
            raise ValidationError("sync operation not found", "JOB_NOT_FOUND")
        events = self.store.stale_events(operation_id)
        return {"operation_id": operation_id, "repository_id": context["repository_id"],
                "target_commit": context.get("target_commit"), "events": events,
                "total": len(events), "truncated": False}

    # Canonical protocol name introduced by module 02.  Keep the original
    # ``stale_event`` entry point for existing clients while exposing the
    # read-oriented alias required by the public contract.
    def stale_event_read(self, arguments):
        return self.stale_event(arguments)

    def snapshot_catalog(self, arguments):
        repository_id=arguments.get("repository_id")
        if not repository_id:
            raise ValidationError("repository_id is required", "CONTEXT_REQUIRED")
        status=arguments.get("status")
        if status is not None and status not in {"staging","published","superseded","rejected","all"}:
            raise ValidationError("invalid snapshot status", "INVALID_STATE")
        try:
            limit=int(arguments.get("page_size", 50)); offset=int(arguments.get("page_token", 0) or 0)
        except (TypeError, ValueError):
            raise ValidationError("page_size and page_token must be integers", "SCHEMA_INVALID")
        if not 1 <= limit <= 100 or offset < 0:
            raise ValidationError("invalid catalog pagination", "SCHEMA_INVALID")
        result=self.store.list_snapshot_catalog(repository_id, arguments.get("target_commit"), status, limit, offset)
        return {"repository_id":repository_id,"target_commit":arguments.get("target_commit"),**result,
                "truncated":result["truncated"]}

    def evidence_verify(self, arguments):
        context = dict(arguments.get("context") or {})
        for key in ("repository_id", "target_commit", "snapshot_id"):
            if key in arguments and key not in context:
                context[key] = arguments[key]
        ids = arguments.get("evidence_ids") or ([arguments.get("evidence_id")] if arguments.get("evidence_id") else [])
        if not context.get("repository_id") or not context.get("target_commit"):
            raise ValidationError("context.repository_id and context.target_commit are required", "CONTEXT_REQUIRED")
        if not ids or any(not isinstance(item, str) or not item for item in ids):
            raise ValidationError("evidence_id or evidence_ids is required", "EVIDENCE_REQUIRED")
        context = dict(context)
        if arguments.get("snapshot_id") or context.get("snapshot_id"):
            context["snapshot_id"] = arguments.get("snapshot_id") or context.get("snapshot_id")
        rows = self.store.evidence(context, list(dict.fromkeys(ids)))
        found = {row["evidence_id"]: row for row in rows}
        missing = sorted(set(ids) - set(found))
        failures = []
        for evidence_id in ids:
            row = found.get(evidence_id)
            if not row:
                continue
            if row.get("source_revision") != context.get("target_commit"):
                failures.append({"evidence_id": evidence_id, "reason": "revision_mismatch"})
            if arguments.get("file_path") and row.get("file_path") != arguments["file_path"]:
                failures.append({"evidence_id": evidence_id, "reason": "location_missing"})
            if arguments.get("start_line") is not None and row.get("start_line") != arguments["start_line"]:
                failures.append({"evidence_id": evidence_id, "reason": "location_mismatch"})
            if arguments.get("end_line") is not None and row.get("end_line") != arguments["end_line"]:
                failures.append({"evidence_id": evidence_id, "reason": "location_mismatch"})
            for key in ("source_hash", "snippet_hash"):
                supplied = arguments.get(key)
                if supplied and row.get(key) != supplied:
                    failures.append({"evidence_id": evidence_id, "reason": "hash_mismatch", "field": key})
        valid = not missing and not failures
        error = None if valid else {"code": "EVIDENCE_REQUIRED" if missing else "EVIDENCE_HASH_MISMATCH",
                                    "retryable": False, "details": {"missing": missing, "failures": failures}}
        return {"valid": valid, "verified": [key for key in ids if key in found and not any(f["evidence_id"] == key for f in failures)],
                "missing": missing, "failures": failures, "error": error,
                "repository_id": context.get("repository_id"), "target_commit": context.get("target_commit"),
                "snapshot_id": context.get("snapshot_id")}

    def impact_closure(self, operation_id: str, context: dict, record_stale_events: bool = True) -> ImpactClosure:
        changes = self.store.sync_changes(operation_id)
        files = [change["file_path"] for change in changes]
        previous_files = [change["previous_file_path"] for change in changes if change.get("previous_file_path")]
        paths = list(dict.fromkeys(files + previous_files))
        nodes = []
        for path in paths:
            nodes.extend(self.store.nodes(context, file_path=path))
        nodes = list({node["node_id"]: node for node in nodes}.values())
        node_ids = [node["node_id"] for node in nodes]
        graph = self.store.graph(context, node_ids, "both", 3, node_budget=100, edge_budget=200) if node_ids else {"nodes": [], "edges": [], "truncated": False}
        closure_nodes = {node["node_id"] for node in graph["nodes"]}
        closure_nodes.update(node_ids)
        edge_ids = [edge["edge_id"] for edge in graph["edges"]]
        semantic_rows = self.store.semantics(context, list(closure_nodes), include_stale=True) if closure_nodes else []
        semantic_ids = [row["semantic_id"] for row in semantic_rows]
        evidence_ids = []
        for row in nodes + graph["nodes"] + graph["edges"] + semantic_rows:
            for evidence_id in row.get("evidence_refs", []):
                if evidence_id not in evidence_ids:
                    evidence_ids.append(evidence_id)
        mapping_ids = []
        for mapping in self.store.business_mappings(context):
            referenced_nodes = {item if isinstance(item, str) else item.get("node_id") for item in mapping.get("nodes", [])}
            referenced_edges = {item if isinstance(item, str) else item.get("edge_id") for item in mapping.get("edges", [])}
            if referenced_nodes & closure_nodes or referenced_edges & set(edge_ids):
                mapping_ids.append(mapping["mapping_id"])
        unresolved = []
        for change in changes:
            if change["change_kind"] == "added" and not any(node.get("file_path") == change["file_path"] for node in nodes):
                unresolved.append({"file": change["file_path"], "reason": "no_analysis_artifact"})
        for change in changes:
            if record_stale_events and change["change_kind"] in {"deleted", "renamed"}:
                event = self.store.create_stale_event({
                    "event_id": f"stale-{operation_id}-{change['file_path']}",
                    "operation_id": operation_id,
                    "repository_id": context["repository_id"],
                    "baseline_commit": change.get("baseline_commit", ""),
                    "target_commit": context["target_commit"],
                    "change_kind": change["change_kind"],
                    "file_path": change["file_path"],
                    "previous_file_path": change.get("previous_file_path"),
                    "reason": "deleted_or_renamed_requires_revalidation",
                    "affected_objects": [],
                })
                self.store.mark_stale_for_event(event)
        return {
            "files": files,
            "previous_files": previous_files,
            "node_ids": sorted(closure_nodes),
            "edge_ids": sorted(set(edge_ids)),
            "semantic_ids": sorted(set(semantic_ids)),
            "evidence_ids": evidence_ids,
            "mapping_ids": sorted(set(mapping_ids)),
            "unresolved": unresolved,
            "truncated": bool(graph.get("truncated")),
        }

    def detect_conflicts(self, operation_id: str, context: dict) -> dict:
        return self._handler().detect_conflicts({"operation_id": operation_id, "context": context})

    def mark_stale_objects(self, impact: ImpactClosure, reason: str) -> None:
        self.store.mark_stale_for_event({"reason": reason, "affected_objects": impact["node_ids"] + impact["edge_ids"]})
