from __future__ import annotations

import uuid
from dataclasses import asdict, dataclass, field, replace


TOOL_VERSION = "storage-mcp/0.1"


@dataclass(frozen=True)
class ExecutionContext:
    repository_id: str
    source_revision: str
    snapshot_id: str
    config_version: str | None
    tool_version: str
    query_trace_id: str
    degraded: bool = False
    degradation_reasons: list[str] = field(default_factory=list)

    @property
    def query_context(self) -> dict[str, str]:
        return {"repository_id": self.repository_id, "target_commit": self.source_revision, "snapshot_id": self.snapshot_id}

    def as_dict(self) -> dict:
        return asdict(self)


def build_execution_context(*, repository_id, source_revision, snapshot_id,
                            config_version=None, tool_version=TOOL_VERSION,
                            query_trace_id=None, degraded=False, degradation_reasons=None):
    return ExecutionContext(
        repository_id=repository_id,
        source_revision=source_revision,
        snapshot_id=snapshot_id,
        config_version=config_version,
        tool_version=tool_version,
        query_trace_id=query_trace_id or uuid.uuid4().hex,
        degraded=bool(degraded),
        degradation_reasons=list(degradation_reasons or []),
    )


def query_response(payload: dict, execution: ExecutionContext, *, truncated=False,
                   truncation_reasons=None, degraded=False, degradation_reasons=None):
    execution = replace(execution, degraded=bool(degraded),
                        degradation_reasons=list(degradation_reasons or []))
    return {
        **payload,
        "execution_context": execution.as_dict(),
        "truncated": bool(truncated),
        "truncation_reasons": list(truncation_reasons or []),
        "degraded": bool(degraded),
        "degradation_reasons": list(degradation_reasons or []),
    }
