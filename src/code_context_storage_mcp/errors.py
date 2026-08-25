from .contracts import DOMAIN_ERROR_CODES
from .validators import ValidationError


class DomainError(ValidationError):
    def __init__(self, message, code, details=None, retryable=None):
        super().__init__(message, code, details, DOMAIN_ERROR_CODES.get(code, False) if retryable is None else retryable)


class SnapshotNotPublishedError(DomainError):
    def __init__(self, repository_id, target_commit, snapshot_id=None):
        super().__init__("published snapshot is required", "SNAPSHOT_NOT_PUBLISHED", {
            "repository_id": repository_id, "requested_revision": target_commit, "snapshot_id": snapshot_id,
        })


class SnapshotStaleError(DomainError):
    def __init__(self, repository_id, target_commit, snapshot_id=None):
        super().__init__("snapshot has been superseded by a newer published snapshot", "SNAPSHOT_STALE", {
            "repository_id": repository_id, "requested_revision": target_commit, "snapshot_id": snapshot_id,
        })


class VersionMismatchError(DomainError):
    def __init__(self, repository_id, target_commit, snapshot_id=None, actual_revision=None):
        super().__init__("requested version does not match snapshot", "VERSION_MISMATCH", {
            "repository_id": repository_id, "requested_revision": target_commit,
            "snapshot_id": snapshot_id, "actual_revision": actual_revision,
        })


class CASVersionMismatchError(DomainError):
    def __init__(self, expected_parent_snapshot_id, actual_parent_snapshot_id):
        super().__init__("active snapshot parent mismatch", "CAS_VERSION_MISMATCH", {
            "expected_parent_snapshot_id": expected_parent_snapshot_id,
            "actual_parent_snapshot_id": actual_parent_snapshot_id,
        })


class UnknownMethodError(ValidationError):
    code = "UNKNOWN_TOOL"
    retryable = False
    details = {}

    def __init__(self, method):
        super().__init__(f"unknown tool: {method} (method not found)", "UNKNOWN_TOOL")


def serialize_domain_error(request_id, exc, execution_context=None):
    if isinstance(exc, UnknownMethodError):
        code, message = -32601, "Method not found"
    elif isinstance(exc, ValidationError):
        code, message = -32602, "Invalid params"
    else:
        code, message = -32603, "Internal error"
    data = {"domain_code": getattr(exc, "code", "internal_error"), "retryable": getattr(exc, "retryable", False), "details": getattr(exc, "details", {}), "execution_context": execution_context}
    return {"jsonrpc": "2.0", "id": request_id, "error": {
        "code": code, "message": message, "data": data,
    }}


jsonrpc_error = serialize_domain_error
