from tests.fixtures.sync_publish_fixture import StdioMcpClient


def _publish(client, repo="catalog-repo", commit="content:test", op="catalog-op"):
    result = client.call("ingest", {
        "context": {"repository_id": repo}, "operation_id": op,
        "repository_path": ".", "scope": {"paths": ["."]},
        "config_version": "consistency-v1", "target_commit": commit,
        "artifacts": {},
    })
    assert result.get("status") == "staging", result
    published = client.call("publish", {
        "context": {"repository_id": repo, "target_commit": commit},
        "operation_id": op, "run_id": result["run_id"],
        "manifest_id": result["manifest_id"], "expected_parent_snapshot_id": None,
    })
    assert published.get("status") == "published", published
    return result, published


def test_snapshot_catalog_exposes_active_published_context_and_pagination(tmp_path):
    with StdioMcpClient(tmp_path / "catalog.db") as client:
        ingest, published = _publish(client)
        catalog = client.call("snapshot_catalog", {"repository_id": "catalog-repo", "status": "all", "page_size": 10})
        assert catalog["total"] >= 1, catalog
        item = next(row for row in catalog["items"] if row["snapshot_id"] == published["snapshot_id"])
        assert item["status"] == "published"
        assert item["active"] is True
        assert item["manifest_id"] == ingest["manifest_id"]
        assert item["target_commit"] == "content:test"
        assert "quality_summary" in item
        assert catalog["truncated"] is False


def test_snapshot_catalog_rejects_invalid_status_and_page(tmp_path):
    with StdioMcpClient(tmp_path / "catalog-invalid.db") as client:
        bad_status = client.call("snapshot_catalog", {"repository_id": "x", "status": "broken"})
        assert bad_status["error"]["code"] == "INVALID_STATE", bad_status
        bad_page = client.call("snapshot_catalog", {"repository_id": "x", "page_size": 0})
        assert bad_page["error"]["code"] == "SCHEMA_INVALID", bad_page


def test_stale_event_response_has_consistency_fields(tmp_path):
    with StdioMcpClient(tmp_path / "stale-fields.db") as client:
        result = client.call("update", {
            "context": {"repository_id": "stale-repo", "target_commit": "new"},
            "operation_id": "stale-fields-op", "baseline_commit": "old", "target_commit": "new",
            "changes": [{"status": "D", "path": "src/Removed.java"}],
            "scope": {"paths": ["."]}, "config_version": "v1",
        })
        assert result.get("status") in {"accepted", "completed", "blocked"}, result
        events = client.call("stale_event", {"context": {"repository_id": "stale-repo", "target_commit": "new"}, "operation_id": "stale-fields-op"})
        assert events.get("events"), events
        event = events["events"][0]
        for field in ("source_snapshot_id", "target_snapshot_id", "changed_paths", "dependency_type", "replacement_refs", "resolved_at", "dismissed", "status"):
            assert field in event, (field, event)
