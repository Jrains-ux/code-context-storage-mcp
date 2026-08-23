import threading

from code_context_storage_mcp.services.idempotency import IdempotencyRegistry
from code_context_storage_mcp.store import Store


def test_atomic_claim_allows_one_owner(tmp_path):
    db = str(tmp_path / "db")
    first = Store(db)
    second = Store(db)
    barrier = threading.Barrier(2)
    outcomes = []

    def claim(store, owner):
        barrier.wait()
        outcomes.append(store.claim_idempotency("tool", "repo", "commit", "key", "hash", owner))

    threads = [threading.Thread(target=claim, args=(first, "one")), threading.Thread(target=claim, args=(second, "two"))]
    for thread in threads: thread.start()
    for thread in threads: thread.join()
    try:
        assert sum(item["state"] == "owner" for item in outcomes) == 1
        assert sum(item["state"] == "running" for item in outcomes) == 1
        assert first.claim_idempotency("tool", "repo", "commit", "key", "different", "three")["state"] == "conflict"
    finally:
        first.close()
        second.close()
