"""M2 Error Retry Classification tests: D-056 (C35/C36), D-017 (C18)."""

import pytest

from code_context_storage_mcp.server import handle
from code_context_storage_mcp.store import Store
from code_context_storage_mcp.validators import ValidationError
from code_context_storage_mcp.publication.contracts import PublishRequest, TransportResponse
from code_context_storage_mcp.publication.adapters import GitLabAdapter
from code_context_storage_mcp.publication.service import publish_one
from tests.fixtures.sync_publish_fixture import complete_manifest


class MockTransport:
    def __init__(self, responses):
        self._responses = list(responses)
        self.calls = 0

    def request(self, *args):
        self.calls += 1
        return self._responses[min(self.calls - 1, len(self._responses) - 1)]


def _req(key="key"):
    return PublishRequest(
        run_id="run-1", repository_id="repo", source_snapshot_id="snap-1",
        source_version="v1", target_type="gitlab", target_ref="ref",
        content="content", idempotency_key=key,
    )


def test_retryable_transient_failure_retries_then_succeeds(tmp_path):
    store = Store(str(tmp_path / "db"))
    try:
        transport = MockTransport([
            TransportResponse(503, {}),
            TransportResponse(201, {"request_id": "req-1", "version": "v1"}),
        ])
        adapter = GitLabAdapter(transport)
        result = publish_one(store, _req("retry-ok"), adapter, max_retries=3)
        assert result.status == "published"
        assert result.retry_count >= 1
        assert result.retryable is False
        assert transport.calls >= 2
    finally:
        store.close()


def test_non_retryable_error_does_not_retry(tmp_path):
    store = Store(str(tmp_path / "db"))
    try:
        transport = MockTransport([TransportResponse(400, {"code": "BAD_REQUEST"})])
        adapter = GitLabAdapter(transport)
        result = publish_one(store, _req("no-retry"), adapter, max_retries=3)
        assert result.status == "failed"
        assert result.retryable is False
        assert transport.calls == 1
    finally:
        store.close()


def test_cas_version_mismatch_does_not_retry(tmp_path):
    store = Store(str(tmp_path / "db"))
    try:
        transport = MockTransport([TransportResponse(422, {"code": "MANIFEST_INVALID"})])
        adapter = GitLabAdapter(transport)
        result = publish_one(store, _req("no-retry-cas"), adapter, max_retries=3)
        assert result.status == "failed"
        assert result.retryable is False
        assert transport.calls == 1
    finally:
        store.close()


def test_evidence_verify_marks_stale_failure(tmp_path):
    store = Store(str(tmp_path / "db"))
    try:
        handle(store, "update", {
            "context": {"repository_id": "repo", "target_commit": "target"},
            "operation_id": "ev-op", "baseline_commit": "base", "target_commit": "target",
            "changes": [{"status": "A", "path": "src/main.py"}],
            "scope": {"paths": ["."]}, "config_version": "v1",
        })
        with store.db:
            store.db.execute(
                "INSERT INTO evidence(evidence_id,repository_id,evidence_type,source_revision,extractor,file_path,start_line,end_line) VALUES (?,?,?,?,?,?,?,?)",
                ("ev-current", "repo", "source_range", "target", "test", "src/main.py", 1, 10),
            )
            store.db.execute(
                "INSERT INTO evidence(evidence_id,repository_id,evidence_type,source_revision,extractor,file_path,start_line,end_line) VALUES (?,?,?,?,?,?,?,?)",
                ("ev-old-rev", "repo", "source_range", "old-commit", "test", "src/main.py", 1, 10),
            )

        ctx = {"repository_id": "repo", "target_commit": "target"}
        ok = handle(store, "evidence_verify", {
            "context": ctx, "operation_id": "ev-op", "evidence_ids": ["ev-current"],
        })
        assert ok["valid"] is True
        assert "ev-current" in ok["verified"]

        stale = handle(store, "evidence_verify", {
            "context": ctx, "operation_id": "ev-op", "evidence_ids": ["ev-old-rev"],
        })
        assert stale["valid"] is False
        has_failure = (
            any(f["reason"] == "revision_mismatch" for f in stale.get("failures", []))
            or "ev-old-rev" in stale.get("missing", [])
        )
        assert has_failure, f"expected stale failure for ev-old-rev, got: {stale}"
    finally:
        store.close()
