import hashlib
import uuid

from ..handlers import Handler
from ..services.idempotency import IdempotencyConflict
from ..validators import ValidationError, context
from ..services.sync_service import SyncService


CHANGE_KINDS = {
    "A": "added",
    "M": "modified",
    "D": "deleted",
    "R": "renamed",
    "added": "added",
    "modified": "modified",
    "deleted": "deleted",
    "renamed": "renamed",
}


class SyncHandler(Handler):
    def __init__(self, store):
        super().__init__(store)
        self.service = SyncService(store)
    @staticmethod
    def _context(arguments):
        value = arguments.get("context")
        context(value)
        return value

    def update(self, arguments):
        value = self._context(arguments)
        required = ("operation_id", "baseline_commit", "target_commit", "scope", "config_version")
        missing = [name for name in required if not arguments.get(name)]
        if missing:
            raise ValidationError("missing update fields: " + ", ".join(missing))
        if arguments["target_commit"] != value["target_commit"]:
            raise ValidationError("target_commit must match context", "version_mismatch")
        if arguments["baseline_commit"] == arguments["target_commit"]:
            raise ValidationError("baseline_commit must differ from target_commit", "version_mismatch")
        changes = self._changes(arguments.get("changes"))
        payload = {
            "operation_id": arguments["operation_id"],
            "repository_id": value["repository_id"],
            "baseline_commit": arguments["baseline_commit"],
            "target_commit": arguments["target_commit"],
            "scope": arguments["scope"],
            "config_version": arguments["config_version"],
            "changes": changes,
        }
        key = arguments.get("idempotency_key")
        owner_id = None
        if key:
            claim = self.idempotency.claim("update", value["repository_id"], value["target_commit"], key, arguments)
            if claim["state"] == "conflict":
                raise ValidationError("idempotency key was used with a different payload", "IDEMPOTENCY_CONFLICT")
            if claim["state"] == "succeeded":
                return claim["result"] or {}
            if claim["state"] == "running":
                return {"status": "running", "idempotent_replay": True, "retryable": True}
            owner_id = claim["owner_id"]
        try:
            self.store.create_sync_operation(payload)
            run = {
                "run_id": "run-" + payload["operation_id"],
                "repository_id": payload["repository_id"], "baseline_commit": payload["baseline_commit"],
                "target_commit": payload["target_commit"], "scope": payload["scope"],
                "config_version": payload["config_version"], "status": "pending",
                "phase": "awaiting_artifacts",
                "progress": {"files": {"required": len(changes), "completed": 0, "failed": 0}},
                "error": None, "checkpoint_id": None,
            }
            self.store.create_analysis_run(payload["operation_id"], run)
            active_snapshot = self.store.active_snapshot(payload["repository_id"])
            if active_snapshot:
                active_snapshot = self.store.snapshot_catalog(active_snapshot.get("snapshot_id"))
            propagation_snapshot = None
            if active_snapshot:
                propagation_snapshot = self.store.create_staging_snapshot(
                    self.store.sync_operation(payload["operation_id"]),
                    {"manifest_id": active_snapshot.get("manifest_id"), "artifact_hash": ""},
                    active_snapshot.get("snapshot_id"),
                )
            source_context = {
                "repository_id": payload["repository_id"],
                "target_commit": payload["baseline_commit"],
                "snapshot_id": active_snapshot.get("snapshot_id") if active_snapshot else None,
            }
            propagation_results = []
            for change in changes:
                if active_snapshot and change["change_kind"] == "renamed" and not change.get("replacement_refs"):
                    raise ValidationError("rename requires replacement evidence", "EVIDENCE_REQUIRED", {"commit_guarantee": "none"})
                event_input = {
                    "event_id": "stale-" + payload["operation_id"] + "-" + change["file_path"],
                    "operation_id": payload["operation_id"], "repository_id": payload["repository_id"],
                    "baseline_commit": payload["baseline_commit"], "target_commit": payload["target_commit"],
                    "change_kind": change["change_kind"], "file_path": change["file_path"],
                    "previous_file_path": change.get("previous_file_path"),
                    "reason": "changed_file_requires_reanalysis", "affected_objects": [],
                    "source_snapshot_id": active_snapshot.get("snapshot_id") if active_snapshot else None,
                    "target_snapshot_id": propagation_snapshot.get("snapshot_id") if propagation_snapshot else None,
                    "replacement_refs": change.get("replacement_refs", []),
                }
                if propagation_snapshot:
                    closure = self.service.impact_closure(
                        payload["operation_id"], source_context,
                        record_stale_events=False,
                    )
                    semantic_rows = self.store.semantics(
                        source_context, closure["node_ids"], include_stale=True,
                    ) if closure["node_ids"] else []
                    semantic_terms = sorted({
                        str(term.get("normalized_term") or term.get("term"))
                        for row in semantic_rows
                        for term in row.get("business_terms", [])
                        if term.get("normalized_term") or term.get("term")
                    })
                    mapping_rows = [
                        row for row in self.store.business_mappings(source_context)
                        if row.get("mapping_id") in set(closure["mapping_ids"])
                    ]
                    business_terms = sorted({
                        str(value).strip().lower()
                        for row in mapping_rows
                        for value in (row.get("title"), row.get("requirement"), row.get("summary"))
                        if value and str(value).strip()
                    })
                    semantic_pairs = [
                        f"{row['semantic_id']}:{term}"
                        for row in semantic_rows for term in semantic_terms
                    ]
                    business_pairs = [
                        f"{row['mapping_id']}:{term}"
                        for row in mapping_rows for term in business_terms
                    ]
                    matrix = {
                        "node": {"affected": closure["node_ids"], "stale": closure["node_ids"], "replacement": []},
                        "edge": {"affected": closure["edge_ids"], "stale": closure["edge_ids"], "replacement": []},
                        "node_semantic": {"affected": closure["semantic_ids"], "stale": closure["semantic_ids"], "candidate": []},
                        "semantic_fts": {"affected_terms": semantic_terms, "removed_pairs": semantic_pairs, "rebuilt_pairs": semantic_pairs},
                        "biz_mapping": {"affected": closure["mapping_ids"], "stale": closure["mapping_ids"], "candidate": []},
                        "business_fts": {"affected_terms": business_terms, "removed_pairs": business_pairs, "rebuilt_pairs": business_pairs},
                    }
                    event_input["affected_objects"] = closure["node_ids"] + closure["edge_ids"] + closure["semantic_ids"] + closure["mapping_ids"]
                    propagation_results.append(self.store.propagate_stale_atomic(event_input, matrix))
                else:
                    event = self.store.create_stale_event(event_input)
                    self.store.mark_stale_for_event(event)
            result = self._operation_result(payload, "accepted")
            if propagation_results:
                result.update({
                    "reference_matrix": propagation_results[-1]["reference_matrix"],
                    "target_staging_snapshot_id": propagation_snapshot.get("snapshot_id"),
                    "active_snapshot_unchanged": True,
                    "old_evidence_trace_only": True,
                    "derived_index_results": propagation_results[-1]["derived_index_results"],
                })
            if key:
                self.idempotency.complete("update", value["repository_id"], value["target_commit"], key, owner_id, result)
            return result
        except Exception as exc:
            if key and owner_id:
                self.idempotency.fail("update", value["repository_id"], value["target_commit"], key, owner_id, {"code": getattr(exc, "code", "WRITE_FAILED"), "message": str(exc), "details": getattr(exc, "details", {}), "retryable": getattr(exc, "retryable", False)})
            if isinstance(exc, IdempotencyConflict):
                raise ValidationError(str(exc), "IDEMPOTENCY_CONFLICT", exc.details) from exc
            raise

    def detect_conflicts(self, arguments):
        operation = self._operation(arguments)
        value = self._context(arguments)
        closure = self.service.impact_closure(operation["operation_id"], value)
        node_ids = closure["node_ids"]
        affected = self.store.nodes(value, ids=node_ids) if node_ids else []
        closure_nodes = self.store.nodes(value, ids=node_ids) if node_ids else []
        closure_edges = self.store.edges(value, closure["edge_ids"]) if closure["edge_ids"] else []
        truncated = closure["truncated"]
        evidence_ids = set(self.store.evidence_ids(value))
        conflicts = []
        for node in affected:
            if node.get("stale"):
                conflicts.append({"kind": "stale_node", "node_id": node["node_id"]})
            missing = sorted(set(node.get("evidence_refs", [])) - evidence_ids)
            if missing:
                conflicts.append({"kind": "missing_evidence", "node_id": node["node_id"], "evidence_ids": missing})
        for edge in closure_edges:
            if edge.get("stale"):
                conflicts.append({"kind": "stale_edge", "edge_id": edge["edge_id"]})
        stale_mappings = sorted(set(self.store.sync_stale_mappings(value)) | set(closure["mapping_ids"]))
        conflicts.extend({"kind": "unresolved", **item} for item in closure["unresolved"])
        conflicts.extend({"kind": "stale_event", "event_id": event["event_id"], "reason": event["reason"]}
                         for event in self.store.stale_events(operation["operation_id"])
                         if event.get("affected_objects"))
        return self._result(operation, "blocked" if conflicts or stale_mappings or truncated else operation["status"], {
            "conflicts": conflicts,
            "stale_mappings": stale_mappings,
            "dependency_closure": {"nodes": [node["node_id"] for node in closure_nodes], "edges": [edge["edge_id"] for edge in closure_edges]},
            "truncated": truncated,
        })

    def check_coverage(self, arguments):
        operation = self._operation(arguments)
        threshold = arguments.get("threshold", 0.8)
        if not isinstance(threshold, (int, float)) or isinstance(threshold, bool) or not 0 <= threshold <= 1:
            raise ValidationError("threshold must be between 0 and 1")
        conflicts = self.detect_conflicts(arguments)
        manifest = self._manifest(arguments, operation)
        items = manifest["items"] if manifest else []
        changed = self.store.sync_changes(operation["operation_id"])
        required_files = {change["file_path"] for change in changed}
        expected_counts = (manifest["manifest"].get("artifact_counts") if manifest else {}) or {}
        dimensions = {"files": "file", "nodes": "node", "edges": "edge", "semantics": "semantic", "evidence": "evidence", "mappings": "mapping"}
        coverage = {}
        for dimension, artifact_type in dimensions.items():
            if dimension == "files" and dimension not in expected_counts:
                expected = len(required_files)
            elif dimension in expected_counts:
                expected = int(expected_counts[dimension])
            else:
                expected = len({item["object_id"] for item in items if item["artifact_type"] == artifact_type})
            completed_items = [item for item in items if item["artifact_type"] == artifact_type and item["status"] == "completed"]
            completed = (len(required_files & {item.get("file_path") for item in completed_items})
                         if dimension == "files" and required_files
                         else len({item["object_id"] for item in completed_items}))
            ratio = 1.0 if expected == 0 else completed / expected
            coverage[dimension] = {"expected": expected, "completed": completed, "ratio": ratio}
        if manifest and manifest["manifest"]["status"] != "completed":
            conflicts["conflicts"].append({"kind": "manifest_incomplete"})
        if manifest:
            validation = self.store.validate_manifest(manifest["manifest"]["manifest_id"])
            if not validation["valid"]:
                conflicts["conflicts"].append({"kind": "manifest_invalid", "errors": validation["errors"]})
        passed = bool(manifest) and not conflicts["conflicts"] and not conflicts["stale_mappings"] and not conflicts["truncated"] and all(item["ratio"] >= threshold for item in coverage.values())
        return self._result(operation, "ready_to_publish" if passed else "blocked", {"coverage": coverage, "threshold": threshold, "passed": passed, "truncated": conflicts["truncated"]})

    def publish(self, arguments):
        operation = self._operation(arguments)
        if not arguments.get("run_id") or not arguments.get("manifest_id"):
            raise ValidationError("publish requires run_id and manifest_id", "SYNC_GATE_BLOCKED")
        if arguments.get("idempotency_key"):
            replay = self.idempotency.lookup("publish", operation["repository_id"], operation["target_commit"], arguments["idempotency_key"], arguments)
            if replay is not None:
                return replay
        # CAS is a publish precondition. Check it before expensive dependency
        # gates so callers receive the deterministic conflict code when the
        # active pointer already moved.
        expected_parent = arguments.get("expected_parent_snapshot_id")
        active = self.store.get_active_snapshot(operation["repository_id"])
        active_id = active.get("snapshot_id") if active else None
        if active_id != expected_parent:
            raise ValidationError("active snapshot changed", "CAS_VERSION_MISMATCH", {"commit_guarantee": "none", "expected_parent_snapshot_id": expected_parent, "actual_parent_snapshot_id": active_id}, retryable=True)
        run = self.store.analysis_run(arguments["run_id"])
        if not run or run["operation_id"] != operation["operation_id"]:
            raise ValidationError("run does not belong to operation", "SYNC_GATE_BLOCKED")
        gate = self.check_coverage(arguments)
        if not gate["passed"]:
            self.store.update_sync_status(operation["operation_id"], "blocked", {"code": "SYNC_GATE_BLOCKED", "gate": gate})
            raise ValidationError("sync gates have not passed", "SYNC_GATE_BLOCKED", {"gate": gate})
        manifest = self._manifest(arguments, operation)
        if not manifest:
            raise ValidationError("manifest is required", "SYNC_GATE_BLOCKED")
        key = arguments.get("idempotency_key")
        owner_id = None
        if key:
            claim = self.idempotency.claim("publish", operation["repository_id"], operation["target_commit"], key, arguments)
            if claim["state"] == "conflict":
                raise ValidationError("idempotency key was used with a different payload", "IDEMPOTENCY_CONFLICT")
            if claim["state"] == "succeeded":
                return claim["result"] or {}
            if claim["state"] == "running":
                return {"status": "running", "retryable": True}
            owner_id = claim["owner_id"]
        snapshot_id = "snapshot-" + uuid.uuid4().hex
        try:
            try:
                staging = self.store.resolve_write_snapshot(operation["operation_id"])
            except ValidationError as exc:
                if exc.code != "SNAPSHOT_NOT_FOUND":
                    raise
                staging = self.store.create_staging_snapshot(operation, {
                    "manifest_id": manifest["manifest"]["manifest_id"],
                    "artifact_hash": manifest["manifest"].get("manifest_hash", ""),
                })
            snapshot_id = staging["snapshot_id"]
            # Generate structural business candidates only when the staging
            # snapshot has no explicit business catalog. Explicit catalog data
            # supplied by a caller must remain authoritative.
            existing_business = self.store.business_directory({"repository_id": operation["repository_id"], "target_commit": operation["target_commit"], "snapshot_id": snapshot_id})
            if not any(existing_business.values()):
                projection_context = {"repository_id": operation["repository_id"], "target_commit": operation["target_commit"]}
                nodes = self.store.nodes(projection_context)
                edges = self.store.query_edges(projection_context)
                evidence = self.store.evidence(projection_context, sorted(self.store.evidence_ids(projection_context)))
                self.service._project_business_candidates(operation, snapshot_id, nodes, edges, evidence)
            if staging["manifest_id"] != manifest["manifest"]["manifest_id"]:
                self.store.db.execute("UPDATE snapshot_catalog SET manifest_id=? WHERE snapshot_id=?", (manifest["manifest"]["manifest_id"], snapshot_id))
            published = self.store.publish_snapshot_cas(operation["operation_id"], snapshot_id, manifest["manifest"]["manifest_id"], arguments.get("expected_parent_snapshot_id"))
            self.store.update_sync_status(operation["operation_id"], "published")
            operation = self.store.sync_operation(operation["operation_id"])
            result = self._result(operation, "published", {"snapshot_id": snapshot_id, "rollback_snapshot_id": published.get("parent_snapshot_id")})
            if key:
                self.idempotency.complete("publish", operation["repository_id"], operation["target_commit"], key, owner_id, result)
            return result
        except Exception as exc:
            if key and owner_id:
                self.idempotency.fail("publish", operation["repository_id"], operation["target_commit"], key, owner_id, {"code": getattr(exc, "code", "WRITE_FAILED"), "message": str(exc), "details": getattr(exc, "details", {}), "retryable": getattr(exc, "retryable", False)})
            if self.store.snapshot_catalog(snapshot_id):
                self.store.db.execute("UPDATE snapshot_catalog SET status='rejected' WHERE snapshot_id=?", (snapshot_id,))
            raise

    def job(self, arguments):
        operation = self._operation(arguments)
        action = arguments.get("action")
        run = self.store.analysis_run_for_operation(operation["operation_id"])
        if not run:
            raise ValidationError("analysis run not found", "JOB_NOT_FOUND")
        if action == "cancel":
            active_before = self.store.active_snapshot(operation["repository_id"])
            self.store.cancel_run(run["run_id"], arguments.get("actor", "system"))
            operation = self.store.update_sync_status(operation["operation_id"], "cancelled", {"code": "CANCELLED"})
            return self._result(operation, "cancelled", {"job_id": operation["operation_id"], "error": operation.get("error"), "active_snapshot_unchanged": self.store.active_snapshot(operation["repository_id"]) == active_before})
        if action == "resume":
            key = arguments.get("idempotency_key")
            owner_id = None
            if key:
                claim = self.idempotency.claim("job_resume", operation["repository_id"], operation["target_commit"], key, arguments)
                if claim["state"] == "conflict":
                    raise ValidationError("operation payload conflicts with prior resume", "OPERATION_PAYLOAD_CONFLICT", {"commit_guarantee": "none"})
                if claim["state"] == "succeeded":
                    return claim["result"] or {}
                if claim["state"] == "running":
                    return {"status": "running", "operation_id": arguments.get("resume_operation_id", operation["operation_id"]), "idempotent_replay": True, "retryable": True}
                owner_id = claim["owner_id"]
            checkpoint = self.store.load_checkpoint(run["run_id"])
            if not checkpoint:
                if key and owner_id: self.idempotency.fail("job_resume", operation["repository_id"], operation["target_commit"], key, owner_id, {"code":"CHECKPOINT_NOT_RESUMABLE","retryable":False})
                raise ValidationError("checkpoint cannot be resumed", "CHECKPOINT_NOT_RESUMABLE", {"commit_guarantee": "none"})
            resume_operation_id = arguments.get("resume_operation_id")
            if not resume_operation_id or resume_operation_id == operation["operation_id"]:
                raise ValidationError("resume requires a new operation identity", "CHECKPOINT_NOT_RESUMABLE", {"commit_guarantee": "none"})
            resumed = self.store.resume_run(run["run_id"], resume_operation_id, arguments.get("actor", "resume-worker"), checkpoint)
            result = self._result(operation, "accepted", {"job_id": operation["operation_id"], "operation_id": resume_operation_id, "resume_of": operation["operation_id"], "checkpoint_id": checkpoint["checkpoint_id"], "active_snapshot_unchanged": True, "idempotent_replay": True, "error": None})
            if key:
                self.idempotency.complete("job_resume", operation["repository_id"], operation["target_commit"], key, owner_id, result)
            return result
        if action == "retry":
            raise ValidationError("retry requires a verified checkpoint and new identity", "CHECKPOINT_NOT_RESUMABLE", {"commit_guarantee": "none"})
        return self._result(operation, operation["status"], {"job_id": operation["operation_id"], "error": operation.get("error")})

    def status(self, arguments):
        value = self._context(arguments)
        operation_id = arguments.get("operation_id")
        operation = self.store.sync_operation_for_context(operation_id, value) if operation_id else (self.store.sync_operations(value) or [None])[0]
        if not operation:
            return {"operation_id": None, "repository_id": value["repository_id"], "target_commit": value["target_commit"], "snapshot_id": None, "status": "absent", "truncated": False, "error": None, "retryable": False}
        snapshot = self.store.active_snapshot(value["repository_id"])
        run = self.store.analysis_run_for_operation(operation["operation_id"])
        return self._result(operation, operation["status"], {"snapshot_id": snapshot["snapshot_id"] if snapshot else None, "analysis_run": run})

    def _manifest(self, arguments, operation):
        manifest_id = arguments.get("manifest_id")
        if manifest_id:
            manifest = self.store.artifact_manifest(manifest_id)
            if manifest and manifest.get("run_id") != arguments.get("run_id", manifest.get("run_id")):
                raise ValidationError("manifest does not belong to run", "SYNC_GATE_BLOCKED")
        else:
            manifest = None
            run = self.store.analysis_run_for_operation(operation["operation_id"])
            if run:
                row = self.store.db.execute("SELECT manifest_id FROM artifact_manifest WHERE run_id=?", (run["run_id"],)).fetchone()
                manifest = self.store.artifact_manifest(row[0]) if row else None
        if not manifest:
            raw = arguments.get("manifest")
            if raw:
                items = raw.pop("items", arguments.get("items", []))
                raw.setdefault("manifest_id", manifest_id or "manifest-" + operation["operation_id"])
                raw.setdefault("run_id", self.store.analysis_run_for_operation(operation["operation_id"])["run_id"])
                raw.setdefault("repository_id", operation["repository_id"]); raw.setdefault("target_commit", operation["target_commit"])
                raw.setdefault("scope", operation["scope"]); raw.setdefault("config_version", operation["config_version"])
                raw.setdefault("status", "completed")
                raw.setdefault("manifest_hash", hashlib.sha256(self.store.enc(items).encode()).hexdigest())
                manifest = self.store.create_artifact_manifest(raw, items)
                run = self.store.analysis_run(raw["run_id"])
                if raw["status"] == "completed" and run and run["status"] == "pending":
                    self.store.update_analysis_run(run["run_id"], "running", "validating", run.get("progress", {}))
                    self.store.update_analysis_run(run["run_id"], "completed", "completed", run.get("progress", {}))
                elif raw["status"] == "completed" and run and run["status"] == "running":
                    self.store.update_analysis_run(run["run_id"], "completed", "completed", run.get("progress", {}))
        return {"manifest": manifest, "items": self.store.artifact_items(manifest["manifest_id"])} if manifest else None

    def _operation(self, arguments):
        value = self._context(arguments)
        operation_id = arguments.get("operation_id")
        if not operation_id:
            raise ValidationError("operation_id is required")
        operation = self.store.sync_operation_for_context(operation_id, value)
        if not operation:
            raise ValidationError("sync operation not found", "not_found")
        return operation

    def _result(self, operation, status, extra):
        return self._operation_result(operation, status) | extra

    @staticmethod
    def _changes(changes):
        if not isinstance(changes, list):
            raise ValidationError("changes must be an array")
        normalized = []
        for change in changes:
            if not isinstance(change, dict) or not change.get("path"):
                raise ValidationError("each change requires a path")
            kind = CHANGE_KINDS.get(change.get("status"))
            if kind is None:
                raise ValidationError("change status must be A, M, D, R, added, modified, deleted, or renamed")
            if kind == "renamed" and not change.get("previous_path"):
                raise ValidationError("renamed changes require previous_path")
            normalized.append({"change_kind": kind, "file_path": change["path"], "previous_file_path": change.get("previous_path"), "replacement_refs": change.get("replacement_refs", [])})
        return normalized

    @staticmethod
    def _operation_result(operation, status, error=None):
        return {
            "operation_id": operation["operation_id"],
            "repository_id": operation["repository_id"],
            "baseline_commit": operation["baseline_commit"],
            "target_commit": operation["target_commit"],
            "changed_files": [change["file_path"] for change in operation["changes"]],
            "status": status,
            "truncated": False,
            "error": error,
            "retryable": False,
        }
