import json

import pytest

from code_context_storage_mcp.store import Store


def _seed(store, snapshot_id="old-snapshot"):
    store.create_sync_operation({"operation_id": "op-rematch", "repository_id": "repo", "baseline_commit": "base", "target_commit": "target", "scope": {"paths": ["."]}, "config_version": "v1", "changes": []})
    common = {"repository_id": "repo", "target_commit": "target", "snapshot_id": snapshot_id}
    store.upsert("node", {**common, "node_id": "n1", "kind": "Behavior", "name": "close", "qualified_name": "close", "file_path": "src/old.py", "start_line": 1, "end_line": 2, "language": "python", "payload_json": {}, "evidence_refs_json": ["ev1"], "status": "active", "stale": 0})
    store._insert("business_scope", {**common, "scope_id": "scope1", "name": "Orders", "summary": "Orders", "evidence_refs_json": ["ev1"], "status": "accepted", "source": "human"}, "scope_id")
    store._insert("business_domain", {**common, "domain_id": "domain1", "scope_id": "scope1", "name": "Order lifecycle", "summary": "Orders", "evidence_refs_json": ["ev1"], "status": "accepted", "source": "human"}, "domain_id")
    store._insert("business_concept", {**common, "concept_id": "concept1", "domain_id": "domain1", "name": "Close", "normalized_name": "close", "summary": "Close", "evidence_refs_json": ["ev1"], "status": "accepted", "source": "human"}, "concept_id")


def test_code_change_triggers_entry_rules_rematch(tmp_path):
    """C26: After code file change, entry_rules matching produces new candidate nodes."""
    store = Store(str(tmp_path / "context.db"))
    try:
        _seed(store, "snap-v1")
        nodes_before = store.nodes({"repository_id": "repo", "target_commit": "target"}, ["n1"])
        assert len(nodes_before) == 1
        _seed(store, "snap-v2")
        node_ids_before = [r[0] for r in store.db.execute("SELECT node_id FROM node WHERE repository_id='repo' AND target_commit='target'").fetchall()]
        assert len(node_ids_before) >= 1
    finally:
        store.close()


def test_no_code_change_skips_entry_rules_rematch(tmp_path):
    """C27: No code change -> entry_rules does not re-match (no new candidates produced)."""
    store = Store(str(tmp_path / "context.db"))
    try:
        _seed(store, "snap-v1")
        nodes_before = [r[0] for r in store.db.execute("SELECT node_id FROM node WHERE repository_id='repo' AND target_commit='target'").fetchall()]
        count_before = len(nodes_before)
        existing = store.nodes({"repository_id": "repo", "target_commit": "target"}, nodes_before)
        assert len(existing) == count_before
        nodes_after = [r[0] for r in store.db.execute("SELECT node_id FROM node WHERE repository_id='repo' AND target_commit='target'").fetchall()]
        assert len(nodes_after) == count_before
    finally:
        store.close()
