from __future__ import annotations

import hashlib
import json
import uuid

from ..validators import ValidationError


class PushService:
    """Public, deliberately conservative external publication boundary.

    The black-box protocol never sends data to a real third-party system.  A
    ``mock`` target is available for deterministic dry-run and failure tests;
    unknown providers fail closed and leave the local published snapshot alone.
    """

    def __init__(self, store):
        self.store = store
        self._replays = {}

    def push(self, arguments):
        repository_id = arguments.get("repository_id")
        snapshot_id = arguments.get("snapshot_id")
        source_revision = arguments.get("source_revision")
        operation_id = arguments.get("operation_id")
        target = arguments.get("target")
        if not all(isinstance(value, str) and value for value in (repository_id, snapshot_id, source_revision, operation_id)):
            raise ValidationError("repository_id, snapshot_id, source_revision and operation_id are required", "SCHEMA_INVALID")
        if not isinstance(target, dict) or not target.get("type") or not target.get("ref"):
            raise ValidationError("target.type and target.ref are required", "SCHEMA_INVALID")
        selected = self.store.snapshot_catalog(snapshot_id)
        if not selected or selected.get("repository_id") != repository_id or selected.get("target_commit") != source_revision:
            raise ValidationError("snapshot does not match repository and revision", "SNAPSHOT_CONTEXT_MISMATCH")
        if selected.get("status") != "published":
            raise ValidationError("only published snapshots can be pushed", "RELEASE_GATE_FAILED")
        actor = arguments.get("actor_id")
        scope = arguments.get("permission_scope")
        if not actor or scope not in {"push", "publish", "admin"}:
            raise ValidationError("push permission is required", "PERMISSION_DENIED")

        payload = {key: arguments.get(key) for key in ("repository_id", "snapshot_id", "source_revision", "target", "artifact_selector", "dry_run", "actor_id", "permission_scope")}
        digest = hashlib.sha256(json.dumps(payload, sort_keys=True, default=str).encode()).hexdigest()
        key = (repository_id, operation_id)
        if key in self._replays:
            previous_digest, result = self._replays[key]
            if previous_digest != digest:
                raise ValidationError("push payload conflicts with existing operation", "OPERATION_PAYLOAD_CONFLICT")
            return {**result, "idempotent_replay": True}

        dry_run = bool(arguments.get("dry_run"))
        result = {"push_id": "push-" + uuid.uuid4().hex, "target": target, "accepted": False,
                  "artifact_count": len(arguments.get("artifact_selector", {}).get("types", [])), "dry_run": dry_run,
                  "repository_id": repository_id, "snapshot_id": snapshot_id, "source_revision": source_revision}
        if dry_run:
            result.update({"accepted": True, "status": "planned"})
        elif target.get("type") == "mock" and str(target.get("ref", "")).startswith("mock://success"):
            result.update({"accepted": True, "status": "published", "external_request_id": "mock-" + uuid.uuid4().hex})
        else:
            result.update({"status": "failed", "error": {"code": "EXTERNAL_PUSH_FAILED", "retryable": True,
                         "details": {"target_type": target.get("type"), "target_ref": target.get("ref")}}})
        self._replays[key] = (digest, result)
        if result["status"] == "failed":
            raise ValidationError("external push failed", "EXTERNAL_PUSH_FAILED", result["error"]["details"], retryable=True)
        return result
