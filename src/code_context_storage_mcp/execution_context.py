from __future__ import annotations

import uuid
from dataclasses import asdict, dataclass


TOOL_VERSION = "storage-mcp/0.1"


@dataclass(frozen=True)
class ExecutionContext:
    repository_id: str
    source_revision: str
    snapshot_id: str
    config_version: str | None
    tool_version: str
    query_trace_id: str

    @property
    def query_context(self) -> dict[str, str]:
        return {"repository_id": self.repository_id, "target_commit": self.source_revision, "snapshot_id": self.snapshot_id}

    def as_dict(self) -> dict:
        return asdict(self)


def build_execution_context(*, repository_id, source_revision, snapshot_id,
                            config_version=None, tool_version=TOOL_VERSION,
                            query_trace_id=None):
    return ExecutionContext(
        repository_id=repository_id,
        source_revision=source_revision,
        snapshot_id=snapshot_id,
        config_version=config_version,
        tool_version=tool_version,
        query_trace_id=query_trace_id or uuid.uuid4().hex,
    )


def query_response(payload: dict, execution: ExecutionContext, *, truncated=False,
                   truncation_reasons=None, degraded=False, degradation_reasons=None):
    return {
        **payload,
        "execution_context": execution.as_dict(),
        "truncated": bool(truncated),
        "truncation_reasons": list(truncation_reasons or []),
        "degraded": bool(degraded),
        "degradation_reasons": list(degradation_reasons or []),
    }
