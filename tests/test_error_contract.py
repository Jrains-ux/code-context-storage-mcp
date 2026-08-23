from code_context_storage_mcp.errors import CASVersionMismatchError, serialize_domain_error


def test_domain_error_serialization_has_stable_transport_and_domain_fields():
    result = serialize_domain_error("request-1", CASVersionMismatchError("parent-a", "parent-b"), {"snapshot_id": "snapshot-1"})
    assert result["error"]["code"] == -32602
    assert result["error"]["data"] == {
        "domain_code": "CAS_VERSION_MISMATCH",
        "retryable": True,
        "details": {"expected_parent_snapshot_id": "parent-a", "actual_parent_snapshot_id": "parent-b"},
        "execution_context": {"snapshot_id": "snapshot-1"},
    }
