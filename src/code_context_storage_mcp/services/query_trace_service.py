from __future__ import annotations

import hashlib
import json
import time
import uuid

from ..validators import ValidationError


class QueryTraceService:
    """Small public trace readback boundary; events are scoped to this server process."""

    def __init__(self):
        self._traces: dict[str, dict] = {}

    def start(self, *, trace_id, repository_id, snapshot_id, source_revision, operation_id):
        trace = {"query_trace_id": trace_id, "repository_id": repository_id,
                 "snapshot_id": snapshot_id, "source_revision": source_revision,
                 "operation_id": operation_id, "events": [], "created_at": time.time()}
        self._traces[trace_id] = trace
        return trace

    def event(self, trace_id, *, tool_name, operation_id, request, status="ok",
              output=None, duration_ms=0, token_cost=0, degraded=False, error=None):
        trace = self._traces.get(trace_id)
        if trace is None:
            return
        request_hash = hashlib.sha256(json.dumps(request or {}, sort_keys=True, ensure_ascii=False, default=str).encode()).hexdigest()
        trace["events"].append({
            "event_id": uuid.uuid4().hex, "sequence": len(trace["events"]) + 1,
            "timestamp": time.time(), "tool_name": tool_name,
            "operation_id": operation_id, "request_hash": request_hash,
            "input_summary": {key: value for key, value in (request or {}).items() if key not in {"query", "repository_path"}},
            "output_summary": output if isinstance(output, dict) else {},
            "duration_ms": duration_ms, "token_cost": token_cost,
            "status": status, "degraded": bool(degraded), "error": error,
        })

    def read(self, arguments):
        trace_id = arguments.get("query_trace_id")
        if not isinstance(trace_id, str) or not trace_id:
            raise ValidationError("query_trace_id is required", "CONTEXT_REQUIRED")
        trace = self._traces.get(trace_id)
        if trace is None:
            raise ValidationError("query trace not found", "QUERY_TRACE_NOT_FOUND", {"query_trace_id": trace_id})
        for key in ("repository_id", "snapshot_id"):
            if arguments.get(key) and arguments[key] != trace.get(key):
                raise ValidationError("query trace context mismatch", "TRACE_CONTEXT_MISMATCH", {"field": key})
        return {"status": "ok", "query_trace_id": trace_id, "events": list(trace["events"]),
                "total": len(trace["events"]), "repository_id": trace["repository_id"],
                "snapshot_id": trace["snapshot_id"], "source_revision": trace["source_revision"]}
