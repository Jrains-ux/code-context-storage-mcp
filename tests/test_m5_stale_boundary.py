import pytest

from code_context_storage_mcp.store import Store


def test_update_with_no_changes_produces_no_stale_event(tmp_path):
    """C34: update with empty changes list -> stale_events returns empty array."""
    store = Store(str(tmp_path / "context.db"))
    try:
        store.create_sync_operation({"operation_id": "op-empty", "repository_id": "repo", "baseline_commit": "base", "target_commit": "target", "scope": {"paths": ["."]}, "config_version": "v1", "changes": []})
        events = store.stale_events("op-empty")
        assert events == []
    finally:
        store.close()


def test_stale_event_read_empty_for_no_changes(tmp_path):
    """C37: stale_event_read(operation_id='nonexistent') returns events==[] (no error)."""
    store = Store(str(tmp_path / "context.db"))
    try:
        events = store.stale_events("nonexistent-op-id")
        assert events == []
    finally:
        store.close()
