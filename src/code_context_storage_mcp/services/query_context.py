from dataclasses import asdict, dataclass

from ..validators import ValidationError


@dataclass(frozen=True)
class QueryExecutionContext:
    repository_id: str
    target_commit: str
    snapshot_id: str
    source_revision: str
    config_version: str = "legacy-config"
    document_id: str | None = None
    context_id: str | None = None
    node_scope: dict | None = None

    @property
    def query_context(self):
        return {"repository_id": self.repository_id, "target_commit": self.target_commit, "snapshot_id": self.snapshot_id}

    def as_response(self):
        return asdict(self)


def resolve_query_context(arguments: dict, *, require_scope: bool = False) -> QueryExecutionContext:
    execution = arguments.get("execution_context") if isinstance(arguments.get("execution_context"), dict) else {}
    repository_id = arguments.get("repository_id") or execution.get("repository_id")
    target_commit = arguments.get("target_commit") or execution.get("source_revision") or execution.get("target_commit")
    snapshot_id = arguments.get("snapshot_id") or execution.get("snapshot_id") or target_commit
    context_id = arguments.get("context_id") or execution.get("context_id")
    node_scope = arguments.get("node_scope") or execution.get("node_scope")
    if not isinstance(repository_id, str) or not repository_id.strip():
        raise ValidationError("repository_id is required", "CONTEXT_REQUIRED")
    if not isinstance(target_commit, str) or not target_commit.strip():
        raise ValidationError("target_commit is required", "CONTEXT_REQUIRED")
    if not isinstance(snapshot_id, str) or not snapshot_id.strip():
        raise ValidationError("snapshot_id is required", "CONTEXT_REQUIRED")
    if execution.get("snapshot_id") and execution["snapshot_id"] != snapshot_id:
        raise ValidationError("snapshot_id must match target_commit", "version_mismatch")
    if execution.get("source_revision") and execution["source_revision"] != target_commit:
        raise ValidationError("source_revision must match target_commit", "version_mismatch")
    if require_scope and not context_id and not isinstance(node_scope, dict):
        raise ValidationError("context_id or node_scope is required", "CONTEXT_REQUIRED")
    return QueryExecutionContext(repository_id, target_commit, snapshot_id, target_commit,
                                 execution.get("config_version") or "legacy-config",
                                 arguments.get("document_id") or execution.get("document_id"), context_id, node_scope)
