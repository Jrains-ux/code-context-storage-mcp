from tests.fixtures.sync_publish_fixture import StdioMcpClient
from tests.blackbox.test_business_catalog_mapping_e2e import _seed


def test_knowledge_generate_requires_accepted_mapping_and_produces_draft(tmp_path):
    with StdioMcpClient(tmp_path / "knowledge.db") as client:
        context, mapping = _seed(client, tmp_path)
        rejected = client.call("knowledge_generate", {**context, "mapping_ids": [mapping["mapping_id"]], "operation_id": "kg-candidate"})
        assert rejected["error"]["code"] == "MAPPING_NOT_ACCEPTED"
        accepted = client.call("confirm", {**context, "mapping_id": mapping["mapping_id"], "expected_version": 1, "status": "accepted", "actor": "reviewer", "evidence_refs": ["ev-timeout"]})
        assert accepted["status"] == "accepted"
        result = client.call("knowledge_generate", {**context, "mapping_ids": [mapping["mapping_id"]], "operation_id": "kg-accepted", "config_version": "cfg-1"})
        assert result["status"] == "draft"
        assert result["knowledge"][0]["status"] == "draft"
        assert result["knowledge"][0]["content_hash"].startswith("sha256:")


def test_knowledge_confirm_reject_and_audit_are_idempotent_and_authorized(tmp_path):
    with StdioMcpClient(tmp_path / "knowledge-audit.db") as client:
        context, mapping = _seed(client, tmp_path)
        client.call("confirm", {**context, "mapping_id": mapping["mapping_id"], "expected_version": 1, "status": "accepted", "actor": "reviewer", "evidence_refs": ["ev-timeout"]})
        generated = client.call("knowledge_generate", {**context, "mapping_ids": [mapping["mapping_id"]], "operation_id": "kg-audit"})
        kid = generated["knowledge_ids"][0]
        forbidden = client.call("knowledge_confirm", {"knowledge_id": kid, "actor": "viewer", "permission_scope": "read", "evidence_refs": ["ev-timeout"], "operation_id": "kc-forbidden"})
        assert forbidden["error"]["code"] == "FORBIDDEN"
        confirmed = client.call("knowledge_confirm", {"knowledge_id": kid, "actor": "reviewer", "permission_scope": "knowledge:confirm", "evidence_refs": ["ev-timeout"], "operation_id": "kc-1"})
        assert confirmed["status"] == "confirmed"
        replay = client.call("knowledge_confirm", {"knowledge_id": kid, "actor": "reviewer", "permission_scope": "knowledge:confirm", "evidence_refs": ["ev-timeout"], "operation_id": "kc-1"})
        assert replay["status"] == "confirmed"
        audit = client.call("confirmation_audit", {**context})
        assert any(item["subject_id"] == kid and item["new_status"] == "confirmed" for item in audit["audits"])
