import pytest
from code_context_storage_mcp.admin_boundary import unsupported_result

@pytest.mark.parametrize("operation", ["snapshot_list","snapshot_switch","snapshot_delete","stale_mapping_cleanup","health_check","export_json","export_csv"])
def test_unsupported_admin_operations_are_explicit(operation):
    result=unsupported_result(operation)
    assert result["status"] == "unsupported" and result["retryable"] is False
    assert result["error"]["code"] == "UNSUPPORTED_OPERATION" and result["next_action"] == "return_to_caller"
