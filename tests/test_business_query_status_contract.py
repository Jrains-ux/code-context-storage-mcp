from code_context_storage_mcp.router import ToolRouter
from code_context_storage_mcp.store import Store
from test_query_read_tools import COMMIT_A, COMMIT_B, seed_query_data


def test_business_mapping_list_preserves_candidate_and_stale_status(tmp_path):
    store = Store(tmp_path / "query-status.db")
    seed_query_data(store)
    store.db.execute("UPDATE biz_mapping SET status='stale', stale_reason='changed_node' WHERE mapping_id='mapping-manual-close'")
    result = ToolRouter(store).dispatch("business_mapping_list", {"repository_id": "orders", "target_commit": COMMIT_A, "context_id": "user-manual-close"})
    assert result["mappings"] == []
    candidate_result = ToolRouter(store).dispatch("business_mapping_list", {"repository_id": "orders", "target_commit": COMMIT_A, "context_id": "user-manual-close", "include_candidates": True})
    assert candidate_result["candidate_structure"] == []


def test_business_mapping_list_rejects_context_from_another_commit(tmp_path):
    store = Store(tmp_path / "query-status-mismatch.db")
    seed_query_data(store)
    result = ToolRouter(store).dispatch("business_mapping_list", {"repository_id": "orders", "target_commit": COMMIT_B, "context_id": "unpaid-order-timeout"})
    assert result["status"] == "stale_or_scope_mismatch"
    assert result["mappings"] == []
