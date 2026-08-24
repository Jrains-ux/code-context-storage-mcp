from tests.fixtures.sync_publish_fixture import StdioMcpClient


def test_catalog_error_is_structured_and_not_traceback(tmp_path):
    with StdioMcpClient(tmp_path / "contract.db") as client:
        response = client.call("snapshot_catalog", {"page_size": "invalid"})
        assert response["error"]["code"] == "CONTEXT_REQUIRED", response
        assert "Traceback" not in str(response)
