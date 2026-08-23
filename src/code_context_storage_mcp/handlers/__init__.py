from ..services.idempotency import IdempotencyRegistry


class Handler:
    def __init__(self, store):
        self.store = store
        self.idempotency = IdempotencyRegistry(store)

    def _write_idempotently(self, tool_name, context, arguments, key, commit):
        owner_id = None
        if key:
            claim = self.idempotency.claim(tool_name, context["repository_id"], context["target_commit"], key, arguments)
            if claim["state"] == "conflict":
                from ..services.idempotency import IdempotencyConflict
                raise IdempotencyConflict()
            if claim["state"] == "succeeded":
                return {**(claim["result"] or {}), "idempotent_replay": True}
            if claim["state"] == "failed":
                error = claim["error"] or {"code": "IDEMPOTENT_WRITE_FAILED"}
                raise ValidationError(error.get("message", "idempotent write previously failed"), error.get("code", "IDEMPOTENT_WRITE_FAILED"), error.get("details", {}), error.get("retryable", False))
            if claim["state"] == "running":
                return {"status": "running", "idempotent_replay": True, "retryable": True}
            owner_id = claim["owner_id"]
        try:
            result = commit()
            if key:
                self.idempotency.complete(tool_name, context["repository_id"], context["target_commit"], key, owner_id, result)
        except Exception as exc:
            if key and owner_id:
                self.idempotency.fail(tool_name, context["repository_id"], context["target_commit"], key, owner_id, {
                    "code": getattr(exc, "code", "WRITE_FAILED"), "message": str(exc),
                    "details": getattr(exc, "details", {}), "retryable": getattr(exc, "retryable", False),
                })
            raise
        return result
