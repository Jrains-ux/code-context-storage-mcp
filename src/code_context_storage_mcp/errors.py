from .validators import ValidationError


class UnknownMethodError(Exception):
    code = "method_not_found"
    retryable = False
    details = {}

    def __init__(self, method):
        super().__init__(f"method not found: {method}")


def jsonrpc_error(request_id, exc):
    if isinstance(exc, ValidationError):
        code, message = -32602, "Invalid params"
    elif isinstance(exc, UnknownMethodError):
        code, message = -32601, "Method not found"
    else:
        code, message = -32603, "Internal error"
    return {"jsonrpc": "2.0", "id": request_id, "error": {
        "code": code, "message": message,
        "data": {"domain_code": getattr(exc, "code", "internal_error"), "retryable": getattr(exc, "retryable", False), "details": getattr(exc, "details", {})},
    }}
