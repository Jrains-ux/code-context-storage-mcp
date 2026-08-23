from pathlib import Path

from code_context_storage_mcp.tool_definitions import TOOL_DEFINITIONS


SKILL_DIR = Path(__file__).parent.parent
ALLOWED_TOOLS = {
    "status",
    "job",
    "detect_conflicts",
    "check_coverage",
    "semantic_fts_rebuild",
}


def read(name):
    return (SKILL_DIR / name).read_text(encoding="utf-8")


def test_skill_structure_and_allowlist_are_present():
    skill = read("SKILL.md")
    assert skill.startswith("---\n")
    assert "name: code-graph-admin" in skill
    assert "repository_id" in skill and "target_commit" in skill
    assert "SQLite" in skill and "Git" in skill
    assert "unsupported" in skill
    for tool in ALLOWED_TOOLS:
        assert f"`{tool}`" in skill


def test_mcp_reference_contains_exact_required_fields():
    contract = read("references/mcp-tool-contract.md")
    expected = {
        "status": "context",
        "job": "context, operation_id",
        "detect_conflicts": "context, operation_id",
        "check_coverage": "context, operation_id",
        "semantic_fts_rebuild": "repository_id, target_commit",
    }
    for tool, fields in expected.items():
        assert f"`{tool}`" in contract
        assert fields in contract


def test_allowlist_matches_registered_fastmcp_definitions():
    assert ALLOWED_TOOLS <= set(TOOL_DEFINITIONS)
    assert TOOL_DEFINITIONS["status"]["inputSchema"]["required"] == ["context"]
    assert TOOL_DEFINITIONS["job"]["inputSchema"]["required"] == ["context", "operation_id"]
    assert TOOL_DEFINITIONS["detect_conflicts"]["inputSchema"]["required"] == ["context", "operation_id"]
    assert TOOL_DEFINITIONS["check_coverage"]["inputSchema"]["required"] == ["context", "operation_id"]
    assert TOOL_DEFINITIONS["semantic_fts_rebuild"]["inputSchema"]["required"] == [
        "repository_id",
        "target_commit",
    ]


def test_workflow_rejects_unsupported_admin_operations():
    workflow = read("function/admin-workflow.md")
    for phrase in ("快照删除", "快照切换", "健康检查", "JSON/CSV 导出", "stale 映射清理"):
        assert phrase in workflow
    assert "unsupported" in workflow


def test_result_contract_preserves_uncertainty_and_version_context():
    result = read("references/result-contract.md")
    for field in (
        "repository_id",
        "target_commit",
        "status",
        "truncated",
        "error",
        "retryable",
        "stale_mappings",
        "dependency_closure",
        "candidate",
        "Evidence",
    ):
        assert field in result
