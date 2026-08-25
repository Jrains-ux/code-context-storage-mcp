import pytest

from code_context_storage_mcp.validators import ValidationError, validate_node

CONTEXT = {"repository_id": "repo", "target_commit": "commit-a"}

PLAINTEXT_CREDENTIALS = {
    "api_key": "sk-live-9f8e7d6c5b4a3210",
    "secret": "hunter2",
    "password": "user:pass",
    "token": "ghp_16characterTOKEN",
    "access_key": "AKIAIOSFODNN7EXAMPLE",
}


def _integration_payload(**extra):
    payload = {"integration_kind": "http_client", "protocol": "http"}
    payload.update(extra)
    return payload


def _integration_node(payload):
    return {
        "node_id": "node-integration", "repository_id": "repo", "target_commit": "commit-a",
        "kind": "Integration", "name": "inventory-client", "qualified_name": "Clients#InventoryClient",
        "file_path": "src/InventoryClient.java", "start_line": 10, "end_line": 20,
        "language": "java", "payload": payload, "evidence_refs": ["ev-1"],
    }


def test_integration_payload_rejects_plaintext_credential_values():
    for key, value in PLAINTEXT_CREDENTIALS.items():
        with pytest.raises(ValidationError) as exc:
            validate_node(_integration_node(_integration_payload(**{key: value})), CONTEXT)
        assert exc.value.code == "CREDENTIAL_PLAINTEXT_FORBIDDEN"
    with pytest.raises(ValidationError) as exc:
        validate_node(_integration_node(_integration_payload(
            endpoint_config_ref="10.0.0.5:5432/inventory:admin123",
        )), CONTEXT)
    assert exc.value.code == "CREDENTIAL_PLAINTEXT_FORBIDDEN"


def test_integration_payload_accepts_controlled_config_refs():
    node = _integration_node(_integration_payload(
        auth_config_ref="config:application.yml#spring.security",
        endpoint_config_ref="config:prod.yaml#inventory.endpoint",
        timeout_config_ref="config:client.yaml#resilience.timeout",
        api_key="config:vault.yml#inventory.api_key",
        token="config:vault.yml#inventory.token",
        **{"x-custom.ref": "team-inventory"},
    ))
    assert validate_node(node, CONTEXT) is None
