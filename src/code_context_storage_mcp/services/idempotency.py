import hashlib
import json
import uuid


class IdempotencyConflict(ValueError):
    code = "IDEMPOTENCY_CONFLICT"
    retryable = False

    def __init__(self, message="idempotency key was used with a different payload"):
        super().__init__(message)
        self.details = {}


def payload_sha256(arguments: dict) -> str:
    encoded = json.dumps(
        arguments,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
    )
    return hashlib.sha256(encoded.encode("utf-8")).hexdigest()


class IdempotencyRegistry:
    def __init__(self, store):
        self.store = store

    def lookup(self, tool_name, repository_id, target_commit, client_key, arguments):
        row = self.store.get_idempotency(
            tool_name, repository_id, target_commit, client_key
        )
        if row is None:
            return None
        digest = payload_sha256(arguments)
        if row["payload_sha256"] != digest:
            raise IdempotencyConflict()
        return row["result"]

    def record(self, tool_name, repository_id, target_commit, client_key, arguments, result):
        self.store.put_idempotency(
            tool_name,
            repository_id,
            target_commit,
            client_key,
            payload_sha256(arguments),
            result,
        )

    def claim(self, tool_name, repository_id, target_commit, client_key, arguments, owner_id=None):
        digest = payload_sha256(arguments)
        return self.store.claim_idempotency(
            tool_name, repository_id, target_commit, client_key, digest, owner_id or uuid.uuid4().hex
        )

    def complete(self, tool_name, repository_id, target_commit, client_key, owner_id, result):
        return self.store.complete_idempotency(tool_name, repository_id, target_commit, client_key, owner_id, result)

    def fail(self, tool_name, repository_id, target_commit, client_key, owner_id, error):
        return self.store.fail_idempotency(tool_name, repository_id, target_commit, client_key, owner_id, error)
