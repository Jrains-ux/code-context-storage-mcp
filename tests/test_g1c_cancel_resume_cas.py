import pytest

from code_context_storage_mcp.server import handle
from code_context_storage_mcp.store import Store
from code_context_storage_mcp.validators import ValidationError
from tests.fixtures.sync_publish_fixture import complete_manifest


def update_args(operation_id="g1c-op"):
    return {
        "context": {"repository_id": "repo", "target_commit": "target"},
        "operation_id": operation_id,
        "baseline_commit": "base",
        "target_commit": "target",
        "changes": [{"status": "A", "path": "new.py"}],
        "scope": {"paths": ["."]},
        "config_version": "v1",
    }


def job_args(operation_id, action, **extra):
    return {
        "context": {"repository_id": "repo", "target_commit": "target"},
        "operation_id": operation_id,
        "action": action,
        **extra,
    }


def save_complete_checkpoint(store, run_id, operation_id):
    return store.save_checkpoint(run_id, {
        "checkpoint_id": "cp-" + operation_id,
        "manifest_id": "manifest-" + operation_id,
        "source_snapshot_id": "source-" + operation_id,
        "target_staging_snapshot_id": "staging-" + operation_id,
        "completed_phase": "validated",
        "completed_object_ids": [],
        "reference_matrix_digest": "a" * 64,
        "payload_digest": "b" * 64,
        "lease_owner": "resume-worker",
        "lease_expires_at": "2999-01-01T00:00:00+00:00",
        "created_at": "2026-08-24T00:00:00+00:00",
    })


def test_cancel_pending_update_is_cancelled_without_active_snapshot(tmp_path):
    store = Store(str(tmp_path / "cancel-pending.db"))
    try:
        handle(store, "update", update_args("cancel-pending"))
        result = handle(store, "job", job_args("cancel-pending", "cancel"))
        assert result["status"] == "cancelled"
        assert store.analysis_run_for_operation("cancel-pending")["status"] == "cancelled"
        assert store.active_snapshot("repo") is None
    finally:
        store.close()


def test_resume_requires_matching_checkpoint_and_new_identity(tmp_path):
    store = Store(str(tmp_path / "resume.db"))
    try:
        handle(store, "update", update_args("resume-op"))
        run = store.analysis_run_for_operation("resume-op")
        store.update_analysis_run(run["run_id"], "running", "failed", {}, error={"code": "FAILURE_INJECTED"})
        store.update_analysis_run(run["run_id"], "failed", "failed", {}, error={"code": "FAILURE_INJECTED"})
        save_complete_checkpoint(store, run["run_id"], "resume-op")
        resumed = handle(store, "job", job_args("resume-op", "resume", resume_operation_id="resume-op-2", idempotency_key="resume-key-2"))
        assert resumed["status"] in {"accepted", "running"}
        assert resumed["resume_of"] == "resume-op"
        assert resumed["active_snapshot_unchanged"] is True
    finally:
        store.close()


def test_wrong_parent_cas_keeps_old_active_snapshot(tmp_path):
    store = Store(str(tmp_path / "cas.db"))
    try:
        handle(store, "update", update_args("cas-op"))
        manifest, items = complete_manifest(store, "cas-op")
        args = {
            "context": {"repository_id": "repo", "target_commit": "target"},
            "operation_id": "cas-op",
            "run_id": "run-cas-op",
            "manifest_id": "manifest-1",
            "manifest": manifest,
            "items": items,
            "expected_parent_snapshot_id": None,
        }
        first = handle(store, "publish", args)
        with pytest.raises(ValidationError) as exc:
            handle(store, "publish", args | {"expected_parent_snapshot_id": "wrong-parent"})
        assert exc.value.code == "CAS_VERSION_MISMATCH"
        assert exc.value.retryable is True
        assert store.active_snapshot("repo")["snapshot_id"] == first["snapshot_id"]
    finally:
        store.close()


def test_resume_replay_and_payload_conflict_do_not_duplicate_transition(tmp_path):
    store = Store(str(tmp_path / "resume-idempotency.db"))
    try:
        handle(store, "update", update_args("resume-idem"))
        run = store.analysis_run_for_operation("resume-idem")
        store.update_analysis_run(run["run_id"], "running", "failed", {}, error={"code": "FAILURE_INJECTED"})
        store.update_analysis_run(run["run_id"], "failed", "failed", {}, error={"code": "FAILURE_INJECTED"})
        save_complete_checkpoint(store, run["run_id"], "resume-idem")
        args = job_args("resume-idem", "resume", resume_operation_id="resume-idem-2", idempotency_key="resume-key", payload="payload-a")
        first = handle(store, "job", args)
        replay = handle(store, "job", args)
        assert replay["idempotent_replay"] is True
        assert replay == first
        with pytest.raises(ValidationError) as exc:
            handle(store, "job", args | {"payload": "payload-b"})
        assert exc.value.code == "OPERATION_PAYLOAD_CONFLICT"
    finally:
        store.close()
