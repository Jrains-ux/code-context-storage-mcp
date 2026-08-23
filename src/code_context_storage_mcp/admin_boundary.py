def unsupported_result(operation: str) -> dict:
    return {
        "operation": operation,
        "status": "unsupported",
        "error": {"code": "UNSUPPORTED_OPERATION", "message": f"Admin operation is not supported: {operation}"},
        "retryable": False,
        "truncated": False,
        "next_action": "return_to_caller",
    }
