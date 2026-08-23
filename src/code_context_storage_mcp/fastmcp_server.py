from __future__ import annotations

from typing import Any

from fastmcp import FastMCP
from fastmcp.tools import FunctionTool

from .router import ToolRouter
from .tool_definitions import TOOL_DEFINITIONS
from .validators import ValidationError
from .contracts import DOMAIN_ERROR_CODES


def _register_tool(mcp: FastMCP, router: ToolRouter, definition: dict[str, Any]) -> None:
    name = definition["name"]

    def dispatch(**arguments: Any) -> dict[str, Any]:
        try:
            return router.dispatch(name, arguments)
        except ValidationError as exc:
            if name in {"update", "detect_conflicts", "check_coverage", "publish", "job", "status"} or exc.code in DOMAIN_ERROR_CODES:
                return {"error": {"code": exc.code, "message": str(exc), "details": exc.details, "retryable": exc.retryable, "execution_context": _error_context(arguments)}}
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
    return {"repository_id": repository_id, "source_revision": target_commit, "snapshot_id": arguments.get("snapshot_id")}


def create_mcp_server(store: Any) -> FastMCP:
    mcp = FastMCP("code-context-storage-mcp", mask_error_details=True)
    router = ToolRouter(store)
    for definition in TOOL_DEFINITIONS.values():
        _register_tool(mcp, router, definition)
    mcp.router = router
    return mcp
