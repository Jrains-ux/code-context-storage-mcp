import asyncio

import pytest
from fastmcp.exceptions import NotFoundError, ToolError

from code_context_storage_mcp.fastmcp_server import create_mcp_server
from code_context_storage_mcp.store import Store


def test_unknown_tool_returns_error_result(tmp_path):
    store = Store(str(tmp_path / "db"))
    try:
        with pytest.raises(NotFoundError):
            asyncio.run(create_mcp_server(store).call_tool("unknown_tool", {}))
    finally:
        store.close()



def test_invalid_node_batch_get_arguments_return_error_result(tmp_path):
    store = Store(str(tmp_path / "db"))
    try:
        with pytest.raises(ToolError, match="Error calling tool 'node_batch_get'"):
            asyncio.run(create_mcp_server(store).call_tool("node_batch_get", {}))
    finally:
        store.close()
