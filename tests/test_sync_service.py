from code_context_storage_mcp.services.sync_service import SyncService
from code_context_storage_mcp.store import Store


def test_sync_service_can_be_used_without_starting_mcp_server(tmp_path):
    store = Store(str(tmp_path / "db"))
    try:
        service = SyncService(store)
        result = service.update({
            "context": {"repository_id": "repo", "target_commit": "target"},
            "operation_id": "sync-1", "baseline_commit": "base", "target_commit": "target",
            "changes": [{"status": "A", "path": "new.py"}], "scope": {"paths": ["."]}, "config_version": "v1",
        })
        assert result["status"] == "accepted"
        assert service.check_coverage({"context": {"repository_id": "repo", "target_commit": "target"}, "operation_id": "sync-1"})["passed"] is False
    finally:
        store.close()
