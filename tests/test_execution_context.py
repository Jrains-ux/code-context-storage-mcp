import re

import pytest

from code_context_storage_mcp.execution_context import build_execution_context
from code_context_storage_mcp.errors import SnapshotNotPublishedError, VersionMismatchError
from code_context_storage_mcp.router import ToolRouter
from code_context_storage_mcp.store import Store


def _published(store, repository_id="repo", commit="commit-a", snapshot_id="snapshot-1", status="published"):
    store.db.execute("INSERT INTO sync_operation(operation_id,repository_id,baseline_commit,target_commit,status,scope_json,config_version,changes_json) VALUES (?,?,?,?,?,?,?,?)", ("op-" + snapshot_id, repository_id, "base", commit, "published", "{}", "v1", "[]"))
    store.db.execute("INSERT INTO analysis_run(run_id,operation_id,repository_id,baseline_commit,target_commit,scope_json,config_version,status,phase,progress_json) VALUES (?,?,?,?,?,?,?,?,?,?)", ("run-" + snapshot_id, "op-" + snapshot_id, repository_id, "base", commit, "{}", "v1", "completed", "completed", "{}"))
    store.db.execute("INSERT INTO artifact_manifest(manifest_id,run_id,repository_id,target_commit,scope_json,config_version,status,manifest_hash,truncation_json) VALUES (?,?,?,?,?,?,?,?,?)", ("manifest-" + snapshot_id, "run-" + snapshot_id, repository_id, commit, "{}", "v1", "completed", "hash", "{}"))
    store.db.execute("INSERT INTO snapshot_catalog(snapshot_id,manifest_id,operation_id,repository_id,target_commit,status,parent_snapshot_id,artifact_hash,metadata_json) VALUES (?,?,?,?,?,?,?,?,?)", (snapshot_id, "manifest-" + snapshot_id, "op-" + snapshot_id, repository_id, commit, status, None, "hash", "{}"))
    if status == "published":
        store.db.execute("INSERT INTO active_snapshot(repository_id,snapshot_id,version) VALUES (?,?,1)", (repository_id, snapshot_id))
    store.db.commit()


def test_execution_context_is_stable_and_generates_trace_id():
    value = build_execution_context(repository_id="repo", source_revision="commit-a", snapshot_id="snapshot-1")
    assert value.repository_id == "repo"
    assert value.source_revision == "commit-a"
    assert value.snapshot_id == "snapshot-1"
    assert re.fullmatch(r"[0-9a-f]{32}", value.query_trace_id)


def test_query_result_contains_execution_context(tmp_path):
    store = Store(str(tmp_path / "db"))
    try:
        _published(store)
        result = ToolRouter(store).dispatch("node_batch_get", {"repository_id": "repo", "target_commit": "commit-a", "node_ids": []})
        assert result["execution_context"]["repository_id"] == "repo"
        assert result["execution_context"]["source_revision"] == "commit-a"
        assert result["execution_context"]["snapshot_id"] == "snapshot-1"
    finally:
        store.close()


def test_query_requires_published_snapshot(tmp_path):
    store = Store(str(tmp_path / "db"))
    try:
        _published(store, status="staging")
        with pytest.raises(SnapshotNotPublishedError) as exc:
            ToolRouter(store).dispatch("node_batch_get", {"repository_id": "repo", "target_commit": "commit-a", "node_ids": []})
        assert exc.value.code == "SNAPSHOT_NOT_PUBLISHED"
    finally:
        store.close()


def test_query_rejects_cross_revision_snapshot(tmp_path):
    store = Store(str(tmp_path / "db"))
    try:
        _published(store, commit="commit-a")
        with pytest.raises(VersionMismatchError):
            ToolRouter(store).dispatch("node_batch_get", {"repository_id": "repo", "target_commit": "commit-b", "node_ids": []})
    finally:
        store.close()
