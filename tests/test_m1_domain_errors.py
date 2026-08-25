import pytest

from code_context_storage_mcp.contracts import DOMAIN_ERROR_CODES
from code_context_storage_mcp.errors import DomainError, serialize_domain_error
from code_context_storage_mcp.router import ToolRouter
from code_context_storage_mcp.services.query_service import QueryService
from code_context_storage_mcp.services.query_trace_service import QueryTraceService
from code_context_storage_mcp.store import Store
from code_context_storage_mcp.validators import ValidationError

MVP_ERROR_CODES = {
    "SNAPSHOT_NOT_PUBLISHED", "SNAPSHOT_STALE", "CONTEXT_REQUIRED",
    "TRAVERSAL_BUDGET_EXCEEDED", "ARTIFACT_CONFLICT", "EVIDENCE_REQUIRED",
    "CAS_VERSION_MISMATCH", "SEMANTIC_EXPANSION_INCOMPLETE",
}


def _catalog_snapshot(store, snapshot_id, status, repository_id="repo", commit="commit-a"):
    store.db.execute(
        "INSERT INTO sync_operation(operation_id,repository_id,baseline_commit,target_commit,status,scope_json,config_version,changes_json) VALUES (?,?,?,?,?,?,?,?)",
        ("op-" + snapshot_id, repository_id, "base", commit, status, "{}", "v1", "[]"),
    )
    store.db.execute(
        "INSERT INTO analysis_run(run_id,operation_id,repository_id,baseline_commit,target_commit,scope_json,config_version,status,phase,progress_json) VALUES (?,?,?,?,?,?,?,?,?,?)",
        ("run-" + snapshot_id, "op-" + snapshot_id, repository_id, "base", commit, "{}", "v1", "completed", "completed", "{}"),
    )
    store.db.execute(
        "INSERT INTO artifact_manifest(manifest_id,run_id,repository_id,target_commit,scope_json,config_version,status,manifest_hash,truncation_json) VALUES (?,?,?,?,?,?,?,?,?)",
        ("manifest-" + snapshot_id, "run-" + snapshot_id, repository_id, commit, "{}", "v1", "completed", "hash", "{}"),
    )
    store.db.execute(
        "INSERT INTO snapshot_catalog(snapshot_id,manifest_id,operation_id,repository_id,target_commit,status,parent_snapshot_id,artifact_hash,metadata_json) VALUES (?,?,?,?,?,?,?,?,?)",
        (snapshot_id, "manifest-" + snapshot_id, "op-" + snapshot_id, repository_id, commit, status, None, "hash", "{}"),
    )
    if status == "published":
        store.db.execute(
            "INSERT INTO active_snapshot(repository_id,snapshot_id,version) VALUES (?,?,1)",
            (repository_id, snapshot_id),
        )
    store.db.commit()


def test_snapshot_stale_code_raises_on_stale_dependency_read(tmp_path):
    store = Store(str(tmp_path / "db"))
    try:
        _catalog_snapshot(store, "snapshot-old", "superseded")
        with pytest.raises(ValidationError) as exc:
            ToolRouter(store).dispatch("node_batch_get", {
                "repository_id": "repo", "target_commit": "commit-a",
                "snapshot_id": "snapshot-old", "node_ids": [],
            })
        assert exc.value.code == "SNAPSHOT_STALE"
        assert exc.value.retryable is False
        assert exc.value.details["snapshot_id"] == "snapshot-old"
        transport = serialize_domain_error("req-stale", exc.value, None)
        assert transport["error"]["code"] == -32602
        assert transport["error"]["data"]["domain_code"] == "SNAPSHOT_STALE"
        assert transport["error"]["data"]["retryable"] is False
    finally:
        store.close()


def test_context_required_raised_for_missing_read_context(tmp_path):
    store = Store(str(tmp_path / "db"))
    try:
        with pytest.raises(ValidationError) as exc:
            ToolRouter(store).dispatch("node_batch_get", {"node_ids": []})
        assert exc.value.code == "CONTEXT_REQUIRED"
    finally:
        store.close()


def test_traversal_budget_exceeded_code_is_structured(tmp_path):
    store = Store(str(tmp_path / "db"))
    try:
        _catalog_snapshot(store, "snapshot-pub", "published")
        router = ToolRouter(store)
        base = {"repository_id": "repo", "target_commit": "commit-a", "snapshot_id": "snapshot-pub"}
        for policy in ({"max_nodes": 0}, {"max_edges": 0}):
            with pytest.raises(ValidationError) as exc:
                router.dispatch("traverse_graph", {**base, "start_node_ids": ["node-a"], "traversal_policy": dict(policy)})
            assert exc.value.code == "TRAVERSAL_BUDGET_EXCEEDED"
            assert exc.value.retryable is False
        transport = serialize_domain_error("req-budget", exc.value, None)
        assert transport["error"]["code"] == -32602
        assert transport["error"]["data"]["domain_code"] == "TRAVERSAL_BUDGET_EXCEEDED"
    finally:
        store.close()


def test_evidence_required_raised_when_no_ids_given(tmp_path):
    store = Store(str(tmp_path / "db"))
    try:
        store.upsert("node", {
            "node_id": "node-a", "repository_id": "repo", "kind": "Behavior", "name": "pay",
            "qualified_name": "Pay#run", "file_path": "src/pay.py", "start_line": 1,
            "end_line": 2, "language": "python", "payload_json": {},
            "evidence_refs_json": [], "target_commit": "commit-a",
        })
        with pytest.raises(ValidationError) as exc:
            ToolRouter(store).dispatch("evidence_get", {"repository_id": "repo", "target_commit": "commit-a"})
        assert exc.value.code == "EVIDENCE_REQUIRED"
        assert exc.value.retryable is False
    finally:
        store.close()


def test_semantic_expansion_incomplete_surfaces_as_degradation_reason(tmp_path, monkeypatch):
    store = Store(str(tmp_path / "db"))
    try:
        _catalog_snapshot(store, "snapshot-pub", "published")
        service = QueryService(store, QueryTraceService())

        def broken_refine(plan, *, provider_available=True):
            raise RuntimeError("semantic provider exploded during second round")

        monkeypatch.setattr(service.semantic, "refine", broken_refine)
        result = service.query({
            "operation_id": "op-expansion", "repository_id": "repo",
            "snapshot_id": "snapshot-pub", "source_revision": "commit-a",
            "query": "自动关单", "options": {},
        })
        assert result["degraded"] is True
        assert "SEMANTIC_EXPANSION_INCOMPLETE" in result["degradation_reasons"]
        assert result["execution_context"]["degraded"] is True
        assert result["confidence"] != "accepted"
    finally:
        store.close()


def test_all_eight_mvp_codes_registered_with_design_retryable_flags():
    assert MVP_ERROR_CODES <= set(DOMAIN_ERROR_CODES)
    for code in MVP_ERROR_CODES:
        error = DomainError(f"trigger {code}", code)
        assert error.retryable is (code == "CAS_VERSION_MISMATCH")
        data = serialize_domain_error("req-1", error, None)["error"]["data"]
        assert set(data) == {"domain_code", "retryable", "details", "execution_context"}
        assert data["domain_code"] == code
        assert data["retryable"] is (code == "CAS_VERSION_MISMATCH")
