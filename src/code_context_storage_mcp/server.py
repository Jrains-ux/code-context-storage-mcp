import argparse
import json
import sys

from .errors import UnknownMethodError, jsonrpc_error
from .router import ToolRouter
from .store import Store
from .tool_definitions import TOOL_DEFINITIONS


def _success(request_id, result):
    return {"jsonrpc": "2.0", "id": request_id, "result": result}


def initialize_response(request_id):
    return _success(request_id, {"protocolVersion": "2025-03-26", "capabilities": {"tools": {}}, "serverInfo": {"name": "code-context-storage-mcp", "version": "0.2.0"}})


def tool_success_response(request_id, result):
    return _success(request_id, {"content": [{"type": "text", "text": json.dumps(result, ensure_ascii=False)}]})


class StorageMCPServer:
    def __init__(self, store):
        self.store = store
        self.router = ToolRouter(store)

    def process(self, request):
        request_id = request.get("id")
        method = request.get("method")
        if method == "notifications/initialized":
            return None
        if method == "initialize":
            return initialize_response(request_id)
        if method == "tools/list":
            return _success(request_id, {"tools": list(TOOL_DEFINITIONS.values())})
        if method == "tools/call":
            params = request.get("params", {})
            result = self.router.dispatch(params.get("name", ""), params.get("arguments", {}))
            return tool_success_response(request_id, result)
        raise UnknownMethodError(method)


# Temporary import compatibility for callers that used the pre-router helper.
handle = lambda store, name, arguments: ToolRouter(store).dispatch(name, arguments)


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("--database", default=".data/context.db")
    store = Store(parser.parse_args(argv).database)
    server = StorageMCPServer(store)
    try:
        for line in sys.stdin:
            request_id = None
            try:
                request = json.loads(line)
                request_id = request.get("id")
                response = server.process(request)
                if response is not None:
                    print(json.dumps(response, ensure_ascii=False), flush=True)
            except Exception as exc:
                print(json.dumps(jsonrpc_error(request_id, exc), ensure_ascii=False), flush=True)
    finally:
        store.close()


if __name__ == "__main__":
    main()
