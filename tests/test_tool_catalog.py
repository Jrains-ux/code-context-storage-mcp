from code_context_storage_mcp.tool_definitions import (
    COMPATIBILITY_ALIASES,
    IMPLEMENTED_CANONICAL_TOOLS,
    PLANNED_TOOLS,
    TOOL_DEFINITIONS,
)


def test_catalog_separates_implemented_planned_and_alias_tools():
    registered = set(TOOL_DEFINITIONS)

    assert IMPLEMENTED_CANONICAL_TOOLS <= registered
    assert not registered & PLANNED_TOOLS
    assert set(COMPATIBILITY_ALIASES) <= registered


def test_query_catalog_declares_path_and_impact_status():
    assert "find_paths" in IMPLEMENTED_CANONICAL_TOOLS | PLANNED_TOOLS
    assert "analyze_impact" in IMPLEMENTED_CANONICAL_TOOLS | PLANNED_TOOLS


def test_canonical_aliases_resolve_to_registered_handlers():
    for alias, canonical in COMPATIBILITY_ALIASES.items():
        assert canonical in TOOL_DEFINITIONS
        assert alias in TOOL_DEFINITIONS
