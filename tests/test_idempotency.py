import pytest

from code_context_storage_mcp.services.idempotency import (
    IdempotencyConflict,
    IdempotencyRegistry,
)


@pytest.fixture
def registry(tmp_path):
    from code_context_storage_mcp.store import Store

    store = Store(str(tmp_path / "db"))
    yield IdempotencyRegistry(store)
    store.close()


def test_same_client_key_is_independent_per_tool_and_commit(registry):
    registry.record(
        "code_facts_commit", "repo", "commit-a", "key-1",
        {"nodes": ["n-1"]}, {"ok": 1},
    )
    assert registry.lookup(
        "edge_batch_upsert", "repo", "commit-a", "key-1", {"edges": ["e-1"]}
    ) is None
    assert registry.lookup(
        "code_facts_commit", "repo", "commit-b", "key-1", {"nodes": ["n-1"]}
    ) is None


def test_same_scope_and_key_with_different_payload_is_rejected(registry):
    registry.record(
        "code_facts_commit", "repo", "commit-a", "key-1",
        {"nodes": ["n-1"]}, {"ok": 1},
    )
    with pytest.raises(IdempotencyConflict):
        registry.lookup(
            "code_facts_commit", "repo", "commit-a", "key-1",
            {"nodes": ["n-2"]},
        )
