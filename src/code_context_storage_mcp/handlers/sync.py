import uuid

from ..handlers import Handler
from ..services.idempotency import IdempotencyConflict
from ..validators import ValidationError, context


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
        try:
            key = arguments.get("idempotency_key")
            if key:
                replay = self.idempotency.lookup("update", value["repository_id"], value["target_commit"], key, arguments)
                if replay is not None:
                    return replay
            self.store.create_sync_operation(payload)
            result = self._operation_result(payload, "accepted")
            if key:
                self.idempotency.record("update", value["repository_id"], value["target_commit"], key, arguments, result)
            return result
        except IdempotencyConflict as exc:
            raise ValidationError(str(exc), "IDEMPOTENCY_CONFLICT", exc.details) from exc

    def detect_conflicts(self, arguments):
        operation = self._operation(arguments)
        value = self._context(arguments)
        changed_paths = [change["file_path"] for change in self.store.sync_changes(operation["operation_id"])]
        affected = self.store.nodes(value, file_path=None)
        affected = [node for node in affected if node["file_path"] in changed_paths]
        node_ids = [node["node_id"] for node in affected]
        closure_nodes, closure_edges, truncated = self.store.graph(value, node_ids, "both", 3, node_budget=100, edge_budget=200) if node_ids else ([], [], False)
        evidence_ids = self.store.evidence_ids(value)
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
        stale_mappings = self.store.sync_stale_mappings(value)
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
        affected = [node for node in self.store.nodes(self._context(arguments)) if node["file_path"] in conflicts["changed_files"]]
        required_files = [change["file_path"] for change in self.store.sync_changes(operation["operation_id"]) if change["change_kind"] in {"modified", "renamed"}]
        if not affected and not required_files:
            coverage = {"files": 1.0, "nodes": 1.0, "edges": 1.0, "evidence": 1.0, "semantics": 1.0}
        elif not affected:
            coverage = {"files": 0.0, "nodes": 0.0, "edges": 1.0, "evidence": 0.0, "semantics": 0.0}
        else:
            semantics = self.store.semantics(self._context(arguments), [node["node_id"] for node in affected])
            evidence_ids = self.store.evidence_ids(self._context(arguments))
            covered_evidence = sum(bool(set(node.get("evidence_refs", [])) & evidence_ids) for node in affected)
            covered_semantics = len({semantic["node_id"] for semantic in semantics})
            coverage = {"files": len({node["file_path"] for node in affected}) / max(1, len(required_files)), "nodes": 1.0, "edges": 1.0 if conflicts["dependency_closure"]["edges"] else 1.0, "evidence": covered_evidence / len(affected), "semantics": covered_semantics / len(affected)}
        passed = not conflicts["conflicts"] and not conflicts["stale_mappings"] and not conflicts["truncated"] and min(coverage.values()) >= threshold
        return self._result(operation, "ready_to_publish" if passed else "blocked", {"coverage": coverage, "threshold": threshold, "passed": passed, "truncated": conflicts["truncated"]})

    def publish(self, arguments):
        operation = self._operation(arguments)
        gate = self.check_coverage(arguments)
        if not gate["passed"]:
            self.store.update_sync_status(operation["operation_id"], "blocked", {"code": "SYNC_GATE_BLOCKED", "gate": gate})
            raise ValidationError("sync gates have not passed", "SYNC_GATE_BLOCKED", {"gate": gate})
        snapshot = self.store.sync_snapshot(operation["operation_id"])
        if snapshot:
            return self._result(operation, "published", {"snapshot_id": snapshot["snapshot_id"], "rollback_snapshot_id": snapshot.get("rollback_snapshot_id")})
        snapshot_id = "snapshot-" + uuid.uuid4().hex
        self.store.update_sync_status(operation["operation_id"], "publishing")
        self.store.create_sync_snapshot({"snapshot_id": snapshot_id, "operation_id": operation["operation_id"], "repository_id": operation["repository_id"], "baseline_commit": operation["baseline_commit"], "target_commit": operation["target_commit"], "status": "published", "rollback_snapshot_id": None, "metadata": {"coverage": gate["coverage"]}})
        operation = self.store.update_sync_status(operation["operation_id"], "published")
        result = self._result(operation, "published", {"snapshot_id": snapshot_id, "rollback_snapshot_id": None})
        key = arguments.get("idempotency_key")
        if key:
            self.idempotency.record("publish", operation["repository_id"], operation["target_commit"], key, arguments, result)
        return result

    def job(self, arguments):
        operation = self._operation(arguments)
        return self._result(operation, operation["status"], {"job_id": operation["operation_id"], "error": operation.get("error")})

    def status(self, arguments):
        value = self._context(arguments)
        operation_id = arguments.get("operation_id")
        operation = self.store.sync_operation_for_context(operation_id, value) if operation_id else (self.store.sync_operations(value) or [None])[0]
        if not operation:
            return {"operation_id": None, "repository_id": value["repository_id"], "target_commit": value["target_commit"], "snapshot_id": None, "status": "absent", "truncated": False, "error": None, "retryable": False}
        snapshot = self.store.sync_snapshot(operation["operation_id"])
        return self._result(operation, operation["status"], {"snapshot_id": snapshot["snapshot_id"] if snapshot else None})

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
            normalized.append({"change_kind": kind, "file_path": change["path"], "previous_file_path": change.get("previous_path")})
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
