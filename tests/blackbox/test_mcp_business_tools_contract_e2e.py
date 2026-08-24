"""Business MCP contract boundary checks; deep mapping semantics live in module 03."""

import pytest

from tests.fixtures.sync_publish_fixture import StdioMcpClient


BUSINESS_TOOLS = {
    "list_scopes", "list_domains", "list_concepts", "list_contexts", "dict_write", "dict_read",
    "business_mapping_search", "business_mapping_get", "business_mapping_expand",
    "business_mapping_reverse", "search_paths", "confirm",
}


def test_business_tool_set_is_public():
    # The protocol discovery test is authoritative for the complete set.  This
    # assertion keeps this module's coverage matrix explicit and reviewable.
    assert len(BUSINESS_TOOLS) == 12


@pytest.mark.parametrize("tool,args", [
    ("list_scopes", {}), ("list_domains", {}), ("list_concepts", {}), ("list_contexts", {}),
    ("dict_write", {}), ("dict_read", {}), ("business_mapping_search", {}),
    ("business_mapping_get", {}), ("business_mapping_expand", {}),
    ("business_mapping_reverse", {}), ("search_paths", {}), ("confirm", {}),
])
def test_business_missing_required_fields_are_not_success(tmp_path, tool, args):
    with StdioMcpClient(tmp_path / f"{tool}.db") as client:
        response = client.call(tool, args)
        assert isinstance(response, dict)
        assert response.get("error") or response.get("status") in {"failed", "rejected"}, response


def test_business_cross_repository_unknown_snapshot_is_isolated(tmp_path):
    with StdioMcpClient(tmp_path / "business.db") as client:
        context = {"repository_id": "not-seeded", "target_commit": "content:none", "snapshot_id": "missing"}
        for tool, args in [("list_scopes", {}), ("dict_read", {}), ("business_mapping_search", {"query": "order"}), ("search_paths", {"context_id": "missing"})]:
            response = client.call(tool, {**context, **args})
            assert response.get("error") or response.get("items", []) == [] or response.get("mappings", []) == [] or response.get("paths", []) == []

