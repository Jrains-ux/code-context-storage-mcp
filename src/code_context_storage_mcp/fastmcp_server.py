from __future__ import annotations

from typing import Any

from fastmcp import FastMCP
from fastmcp.tools import FunctionTool

from .router import ToolRouter
from .tool_definitions import TOOL_DEFINITIONS
from .validators import ValidationError


def _register_tool(mcp: FastMCP, router: ToolRouter, definition: dict[str, Any]) -> None:
    name = definition["name"]

    def dispatch(**arguments: Any) -> dict[str, Any]:
        try:
            return router.dispatch(name, arguments)
        except ValidationError as exc:
            if name in {"update", "detect_conflicts", "check_coverage", "publish", "job", "status"}:
                return {"error": {"code": exc.code, "message": str(exc), "details": exc.details, "retryable": exc.retryable}}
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


def create_mcp_server(store: Any) -> FastMCP:
    mcp = FastMCP("code-context-storage-mcp", mask_error_details=True)
    router = ToolRouter(store)
    for definition in TOOL_DEFINITIONS.values():
        _register_tool(mcp, router, definition)
    mcp.router = router
    return mcp
