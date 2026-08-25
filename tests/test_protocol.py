import asyncio

import pytest
from fastmcp.exceptions import NotFoundError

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
        result = asyncio.run(create_mcp_server(store).call_tool("node_batch_get", {}))
        assert result.structured_content["status"] == "failed"
        assert result.structured_content["error"]["code"] == "CONTEXT_REQUIRED"
    finally:
        store.close()
