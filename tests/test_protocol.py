import json

from code_context_storage_mcp.server import StorageMCPServer
from code_context_storage_mcp.store import Store


class Client:
    def __init__(self, server):
        self.server = server

    def request(self, request):
        try:
            return self.server.process(request)
        except Exception as exc:
            from code_context_storage_mcp.errors import jsonrpc_error
            return jsonrpc_error(request.get("id"), exc)


def test_unknown_method_uses_json_rpc_method_not_found_code(tmp_path):
    store = Store(str(tmp_path / "db")); client = Client(StorageMCPServer(store))
    response = client.request({"jsonrpc": "2.0", "id": 1, "method": "missing"})
    store.close()
    assert response["error"]["code"] == -32601
    assert response["error"]["data"]["domain_code"] == "method_not_found"


def test_validation_error_uses_invalid_params_and_domain_data(tmp_path):
    store = Store(str(tmp_path / "db")); client = Client(StorageMCPServer(store))
    response = client.request({"jsonrpc": "2.0", "id": 2, "method": "tools/call", "params": {"name": "node_batch_get", "arguments": {}}})
    store.close()
    assert response["error"]["code"] == -32602
    assert response["error"]["data"]["domain_code"] == "validation_error"
    assert response["error"]["data"]["retryable"] is False
