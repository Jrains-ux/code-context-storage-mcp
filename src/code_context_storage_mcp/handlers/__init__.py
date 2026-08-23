from ..services.idempotency import IdempotencyRegistry


class Handler:
    def __init__(self, store):
        self.store = store
        self.idempotency = IdempotencyRegistry(store)

    def _write_idempotently(self, tool_name, context, arguments, key, commit):
        if key:
            replay = self.idempotency.lookup(
                tool_name, context["repository_id"], context["target_commit"], key, arguments
            )
            if replay is not None:
                return {**replay, "idempotent_replay": True}
        result = commit()
        if key:
            self.idempotency.record(
                tool_name, context["repository_id"], context["target_commit"], key,
                arguments, result,
            )
        return {**result, "idempotent_replay": False}
