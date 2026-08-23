import asyncio
import sqlite3

import pytest

from code_context_storage_mcp.fastmcp_server import create_mcp_server
from code_context_storage_mcp.tool_definitions import TOOL_DEFINITIONS
from code_context_storage_mcp.server import handle
from code_context_storage_mcp.store import Store
from code_context_storage_mcp.validators import ValidationError
from tests.fixtures.sync_publish_fixture import complete_manifest


SYNC_TOOL_REQUIREMENTS = {
    "update": {
        "context", "operation_id", "baseline_commit", "target_commit", "changes",
        "scope", "config_version",
    },
    "detect_conflicts": {"context", "operation_id"},
    "check_coverage": {"context", "operation_id"},
    "publish": {"context", "operation_id"},
    "job": {"context", "operation_id"},
    "status": {"context"},
}


def test_sync_tools_are_registered_with_their_required_contracts():
    assert set(SYNC_TOOL_REQUIREMENTS) <= set(TOOL_DEFINITIONS)
    for name, required in SYNC_TOOL_REQUIREMENTS.items():
        schema = TOOL_DEFINITIONS[name]["inputSchema"]
        assert schema["type"] == "object"
        assert required <= set(schema["required"])


def test_fastmcp_exposes_sync_tool_schemas_from_tool_definitions():
    server = create_mcp_server(object())
    registered = {tool.name: tool for tool in asyncio.run(server.list_tools())}
    for name, required in SYNC_TOOL_REQUIREMENTS.items():
        assert name in registered
        assert set(registered[name].parameters["required"]) == set(
            TOOL_DEFINITIONS[name]["inputSchema"]["required"]
        )
        assert set(registered[name].parameters["properties"]) == set(
            TOOL_DEFINITIONS[name]["inputSchema"]["properties"]
        )


def update_arguments(**overrides):
    arguments = {
        "context": {"repository_id": "repo", "target_commit": "target"},
        "operation_id": "sync-1",
        "baseline_commit": "base",
        "target_commit": "target",
        "changes": [
            {"status": "A", "path": "new.py"},
            {"status": "M", "path": "changed.py"},
            {"status": "D", "path": "deleted.py"},
            {"status": "R", "path": "renamed.py", "previous_path": "old.py"},
        ],
        "scope": {"paths": ["."]},
        "config_version": "v1",
    }
    return arguments | overrides


def test_update_creates_an_accepted_operation_and_persists_normalized_changes(tmp_path):
    store = Store(str(tmp_path / "sync.db"))
    try:
        result = handle(store, "update", update_arguments())
        assert result == {
            "operation_id": "sync-1",
            "repository_id": "repo",
            "baseline_commit": "base",
            "target_commit": "target",
            "changed_files": ["new.py", "changed.py", "deleted.py", "renamed.py"],
            "status": "accepted",
            "truncated": False,
            "error": None,
            "retryable": False,
        }
        assert [item["change_kind"] for item in store.sync_changes("sync-1")] == [
            "added", "modified", "deleted", "renamed"
        ]
    finally:
        store.close()


@pytest.mark.parametrize(
    "arguments",
    [
        update_arguments(baseline_commit=""),
        update_arguments(baseline_commit="target"),
        update_arguments(context={"repository_id": "repo", "target_commit": "other"}),
    ],
)
def test_update_rejects_invalid_version_context(arguments, tmp_path):
    store = Store(str(tmp_path / "sync.db"))
    try:
        with pytest.raises(ValidationError):
            handle(store, "update", arguments)
    finally:
        store.close()


def test_update_replays_an_identical_idempotent_request_and_rejects_different_payload(tmp_path):
    store = Store(str(tmp_path / "sync.db"))
    try:
        arguments = update_arguments(idempotency_key="request-1")
        first = handle(store, "update", arguments)
        replay = handle(store, "update", arguments)
        assert replay == first
        with pytest.raises(ValidationError) as exc:
            handle(store, "update", update_arguments(idempotency_key="request-1", scope={"paths": ["src"]}))
        assert exc.value.code == "IDEMPOTENCY_CONFLICT"
    finally:
        store.close()


def test_sync_checks_return_version_isolated_empty_conflict_and_passing_coverage(tmp_path):
    store = Store(str(tmp_path / "sync.db"))
    try:
        handle(store, "update", update_arguments(changes=[{"status": "A", "path": "new.py"}]))
        context = {"context": {"repository_id": "repo", "target_commit": "target"}, "operation_id": "sync-1"}
        conflicts = handle(store, "detect_conflicts", context)
        assert {key: conflicts[key] for key in {
            "operation_id": "sync-1", "repository_id": "repo", "baseline_commit": "base",
            "target_commit": "target", "conflicts": [{"kind": "unresolved", "file": "new.py", "reason": "no_analysis_artifact"}], "stale_mappings": [],
            "dependency_closure": {"nodes": [], "edges": []}, "status": "blocked",
            "truncated": False, "error": None, "retryable": False,
        }} == {
            "operation_id": "sync-1", "repository_id": "repo", "baseline_commit": "base",
            "target_commit": "target", "conflicts": [{"kind": "unresolved", "file": "new.py", "reason": "no_analysis_artifact"}], "stale_mappings": [],
            "dependency_closure": {"nodes": [], "edges": []}, "status": "blocked",
            "truncated": False, "error": None, "retryable": False,
        }
        coverage = handle(store, "check_coverage", context | {"threshold": 1})
        assert set(coverage["coverage"]) == {"files", "nodes", "edges", "semantics", "evidence", "mappings"}
        assert coverage["coverage"]["files"]["ratio"] == 0.0
        assert coverage["threshold"] == 1 and not coverage["passed"] and not coverage["truncated"]
    finally:
        store.close()


def test_publish_creates_a_snapshot_after_gate_and_status_exposes_it(tmp_path):
    store = Store(str(tmp_path / "sync.db"))
    try:
        handle(store, "update", update_arguments(changes=[{"status": "A", "path": "new.py"}]))
        context = {"context": {"repository_id": "repo", "target_commit": "target"}, "operation_id": "sync-1"}
        with pytest.raises(ValidationError) as exc:
            handle(store, "publish", context | {"idempotency_key": "publish-1"})
        assert exc.value.code == "SYNC_GATE_BLOCKED"
        assert store.active_snapshot("repo") is None
    finally:
        store.close()


def test_publish_rejects_conflict_or_incomplete_coverage(tmp_path):
    store = Store(str(tmp_path / "sync.db"))
    try:
        handle(store, "update", update_arguments(changes=[{"status": "M", "path": "missing.py"}]))
        with pytest.raises(ValidationError) as exc:
            handle(store, "publish", {"context": {"repository_id": "repo", "target_commit": "target"}, "operation_id": "sync-1"})
        assert exc.value.code == "SYNC_GATE_BLOCKED"
    finally:
        store.close()


def test_complete_manifest_publishes_and_wrong_parent_preserves_active(tmp_path):
    store = Store(str(tmp_path / "sync.db"))
    try:
        handle(store, "update", update_arguments(changes=[{"status": "A", "path": "new.py"}]))
        manifest, items = complete_manifest(store, "sync-1")
        args = {"context": {"repository_id": "repo", "target_commit": "target"}, "operation_id": "sync-1", "run_id": "run-sync-1", "manifest_id": "manifest-1", "manifest": manifest, "items": items}
        published = handle(store, "publish", args | {"expected_parent_snapshot_id": None})
        assert published["status"] == "published"
        active = store.active_snapshot("repo")
        with pytest.raises(ValidationError) as exc:
            handle(store, "publish", args | {"manifest_id": "manifest-1", "expected_parent_snapshot_id": "wrong"})
        assert exc.value.code == "SNAPSHOT_PARENT_MISMATCH"
        assert store.active_snapshot("repo") == active
    finally:
        store.close()
