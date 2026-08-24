"""Public protocol-v2 metadata and compatibility checks."""

from tests.fixtures.sync_publish_fixture import StdioMcpClient
from tests.blackbox.test_mcp_protocol_contract_e2e import _seed, _ctx


def test_success_envelope_has_request_and_execution_context(tmp_path):
    with StdioMcpClient(tmp_path / "envelope.db") as client:
        _, published = _seed(client)
        response = client.call("get_nodes", {
            **_ctx(published["snapshot_id"]), "node_ids": [],
            "request_id": "req-envelope-1", "operation_id": "op-read-1",
            "schema_version": "mcp.v2", "tool_version": "code-context-mcp/2.0",
        })
        assert response["request_id"] == "req-envelope-1"
        assert response["operation_id"] == "op-read-1"
        assert response["schema_version"] == "mcp.v2"
        assert response["tool_version"] == "code-context-mcp/2.0"
        assert response["execution_context"]["repository_id"] == "protocol-orders"
        assert "degraded" in response and "truncated" in response


def test_schema_negotiation_and_request_id_errors(tmp_path):
    with StdioMcpClient(tmp_path / "negotiation.db") as client:
        missing_request = client.call("get_nodes", {
            "repository_id": "protocol-orders", "target_commit": "content:protocol-v1",
            "node_ids": [], "schema_version": "mcp.v2",
        })
        assert missing_request["error"]["code"] == "REQUEST_ID_REQUIRED"
        unsupported = client.call("get_nodes", {
            "repository_id": "protocol-orders", "target_commit": "content:protocol-v1",
            "node_ids": [], "request_id": "req-old", "schema_version": "mcp.v1",
        })
        assert unsupported["error"]["code"] == "UNSUPPORTED_SCHEMA_VERSION"
        old_client = client.call("get_nodes", {
            "repository_id": "protocol-orders", "target_commit": "content:protocol-v1", "node_ids": []
        })
        assert "request_id" in old_client

