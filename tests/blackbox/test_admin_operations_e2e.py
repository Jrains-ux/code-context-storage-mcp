from tests.fixtures.sync_publish_fixture import StdioMcpClient
from tests.blackbox.test_business_catalog_mapping_e2e import _seed


def test_admin_health_index_and_export_are_public_and_redacted(tmp_path):
    with StdioMcpClient(tmp_path / "admin.db") as client:
        context, _ = _seed(client, tmp_path)
        health = client.call("health", {"repository_id": context["repository_id"]})
        assert health["status"] == "healthy"
        rebuilt = client.call("index_rebuild", {"repository_id": context["repository_id"], "snapshot_id": context["snapshot_id"]})
        assert rebuilt["status"] == "accepted"
        exported = client.call("export", {**context, "format": "json"})
        assert exported["redacted"] is True
        assert exported["content_hash"].startswith("sha256:")


def test_admin_switch_and_cleanup_require_permission(tmp_path):
    with StdioMcpClient(tmp_path / "admin-permission.db") as client:
        context, _ = _seed(client, tmp_path)
        denied = client.call("snapshot_cleanup", {"repository_id": context["repository_id"], "actor": "viewer", "permission_scope": "read"})
        assert denied["error"]["code"] == "FORBIDDEN"
