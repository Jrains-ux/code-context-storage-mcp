from pathlib import Path

from code_context_storage_mcp.contracts import COMPATIBILITY_ALIASES, IMPLEMENTED_CANONICAL_TOOLS


ROOT = Path(__file__).resolve().parents[1]


def test_query_skill_has_required_files():
    for relative in (
        "SKILL.md",
        "function/query-code-context.md",
        "references/mcp-tool-contract.md",
        "references/result-contract.md",
        "scripts/validate_skill_structure.py",
    ):
        assert (ROOT / relative).is_file(), relative


def test_query_skill_uses_only_read_tools_and_requires_a_commit():
    text = (ROOT / "SKILL.md").read_text(encoding="utf-8")
    for tool in (
        "`semantic_term_search`", "`business_directory_get`",
        "`business_context_list`", "`business_mapping_list`",
        "`node_batch_get`", "`graph_context_get`", "`evidence_batch_get`",
        "`search_nodes`", "`traverse_graph`", "`find_paths`",
        "`analyze_impact`", "`code_context_get`",
    ):
        assert tool in text
    assert "`target_commit`" in text
    assert "`entry_node_ids`" in text
    assert "`truncation_reason`" in text
    for forbidden in (
        "`code_facts_commit`", "`edge_batch_upsert`",
        "`node_semantic_batch_upsert`", "`business_mappings_batch_upsert`",
        "sqlite3.connect", "SELECT ",
    ):
        assert forbidden not in text


def test_query_skill_declares_catalog_names_and_preserves_control_fields():
    text = (ROOT / "SKILL.md").read_text(encoding="utf-8")
    contract = (ROOT / "references" / "mcp-tool-contract.md").read_text(encoding="utf-8")
    for name in ("get_nodes", "evidence_get", "code_context_get", "search_nodes", "get_edges", "traverse_graph", "find_paths", "analyze_impact"):
        assert name in IMPLEMENTED_CANONICAL_TOOLS
        assert f"`{name}`" in text
        assert name in contract
    for alias, target in COMPATIBILITY_ALIASES.items():
        assert alias in text and target in text
    for field in ("candidate", "ai_inferred", "truncated", "truncation_reason"):
        assert field in text
