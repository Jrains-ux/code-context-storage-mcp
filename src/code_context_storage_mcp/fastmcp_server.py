from __future__ import annotations

from typing import Any

from fastmcp import FastMCP
from fastmcp.tools import FunctionTool

from .router import ToolRouter
from .tool_definitions import TOOL_DEFINITIONS
from .validators import ValidationError
from .contracts import DOMAIN_ERROR_CODES
import uuid

PROTOCOL_SCHEMA_VERSION = "mcp.v2"
PROTOCOL_TOOL_VERSION = "code-context-mcp/2.0"


def _request_meta(arguments: dict[str, Any]) -> dict[str, str]:
    """Return protocol metadata without breaking legacy tool payloads."""
    return {
        "request_id": arguments.get("request_id") or "req-" + uuid.uuid4().hex,
        "operation_id": arguments.get("operation_id") or arguments.get("idempotency_key") or "",
        "schema_version": PROTOCOL_SCHEMA_VERSION,
        "tool_version": PROTOCOL_TOOL_VERSION,
    }


def _validate_protocol_meta(arguments: dict[str, Any], tool_name: str | None = None) -> None:
    schema = arguments.get("schema_version")
    if schema is not None:
        if tool_name in {"skill_trigger", "skill_status", "skill_events"} and schema.startswith("skill."):
            if schema != "skill.v1":
                raise ValidationError("skill schema major version is unsupported", "UNSUPPORTED_SCHEMA_VERSION")
            return
        if not isinstance(schema, str) or not schema.startswith("mcp."):
            raise ValidationError("schema_version must be a supported MCP version", "SCHEMA_INVALID")
        if schema.split(".", 1)[1].split(".", 1)[0] != "v2":
            raise ValidationError("schema major version is unsupported", "UNSUPPORTED_SCHEMA_VERSION")
        if not arguments.get("request_id"):
            raise ValidationError("request_id is required for mcp.v2", "REQUEST_ID_REQUIRED")
    tool_version = arguments.get("tool_version")
    if tool_version is not None and (not isinstance(tool_version, str) or not tool_version.startswith("code-context-mcp/2.")):
        raise ValidationError("tool version is unsupported", "TOOL_VERSION_UNSUPPORTED")


def _register_tool(mcp: FastMCP, router: ToolRouter, definition: dict[str, Any]) -> None:
    name = definition["name"]

    def dispatch(**arguments: Any) -> dict[str, Any]:
        try:
            _validate_protocol_meta(arguments, name)
            result = router.dispatch(name, arguments)
            if not isinstance(result, dict):
                result = {"data": result}
            # Keep existing top-level result fields for legacy clients while
            # adding the protocol-v2 metadata required by new clients.
            return {**_request_meta(arguments), **result}
        except ValidationError as exc:
            if name in {"ingest", "update", "detect_conflicts", "check_coverage", "publish", "job", "status", "query", "query_trace_read", "snapshot_catalog", "push", "evidence_verify", "stale_event_read", "job_cancel", "job_resume", "skill_trigger", "skill_status", "skill_events", "mining_discover", "mining_run", "knowledge_generate", "knowledge_confirm", "knowledge_reject", "knowledge_command_status", "evaluation_golden_set", "evaluation_run", "evaluation_get", "snapshot_switch", "snapshot_cleanup", "health", "index_rebuild", "export", "confirmation_audit"} or exc.code in DOMAIN_ERROR_CODES:
                context = _error_context(arguments) or {}
                return {**_request_meta(arguments), "status": "failed", "error": {"code": exc.code, "message": str(exc), "details": exc.details, "retryable": exc.retryable, "execution_context": context}, "execution_context": context}
            raise

    mcp.add_tool(
        FunctionTool(
            name=name,
            description=definition["description"],
            parameters=definition["inputSchema"],
            fn=dispatch,
            run_in_thread=False,
        )
    )


def _error_context(arguments: dict[str, Any]) -> dict[str, Any] | None:
    repository_id = arguments.get("repository_id")
    target_commit = arguments.get("target_commit")
    if isinstance(arguments.get("context"), dict):
        repository_id = arguments["context"].get("repository_id", repository_id)
        target_commit = arguments["context"].get("target_commit", target_commit)
    if not repository_id and not target_commit:
        return None
    return {"repository_id": repository_id, "source_revision": target_commit, "snapshot_id": arguments.get("snapshot_id"),
            "schema_version": PROTOCOL_SCHEMA_VERSION, "tool_version": PROTOCOL_TOOL_VERSION,
            "query_trace_id": arguments.get("query_trace_id"), "degraded": False, "degradation_reasons": []}


def create_mcp_server(store: Any) -> FastMCP:
    mcp = FastMCP("code-context-storage-mcp", mask_error_details=True)
    router = ToolRouter(store)
    for definition in TOOL_DEFINITIONS.values():
        _register_tool(mcp, router, definition)
    mcp.router = router
    return mcp
