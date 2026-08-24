import asyncio

from code_context_storage_mcp.fastmcp_server import create_mcp_server
from code_context_storage_mcp.store import Store


def test_fastmcp_snapshot_error_preserves_domain_fields(tmp_path):
    store = Store(str(tmp_path / "db"))
    try:
        result = asyncio.run(create_mcp_server(store).call_tool("node_batch_get", {
            "repository_id": "repo", "target_commit": "commit-a", "node_ids": [],
        }))
        error = result.structured_content["error"]
        assert error["code"] == "SNAPSHOT_NOT_PUBLISHED"
        assert error["retryable"] is False
        assert error["details"]["repository_id"] == "repo"
        assert {key: error["execution_context"][key] for key in ("repository_id", "source_revision", "snapshot_id")} == {"repository_id": "repo", "source_revision": "commit-a", "snapshot_id": None}
        assert error["execution_context"]["schema_version"] == "mcp.v2"
    finally:
        store.close()
