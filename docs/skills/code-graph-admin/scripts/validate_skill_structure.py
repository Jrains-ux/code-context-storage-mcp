from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
REQUIRED_FILES = (
    ROOT / "SKILL.md",
    ROOT / "function" / "admin-workflow.md",
    ROOT / "references" / "mcp-tool-contract.md",
    ROOT / "references" / "result-contract.md",
    ROOT / "tests" / "test_skill_contract.py",
)
ALLOWED_TOOLS = (
    "status",
    "job",
    "detect_conflicts",
    "check_coverage",
    "semantic_fts_rebuild",
)


def main():
    missing = [str(path) for path in REQUIRED_FILES if not path.is_file()]
    if missing:
        raise SystemExit("missing required files: " + ", ".join(missing))

    skill = (ROOT / "SKILL.md").read_text(encoding="utf-8")
    workflow = (ROOT / "function" / "admin-workflow.md").read_text(encoding="utf-8")
    contract = (ROOT / "references" / "mcp-tool-contract.md").read_text(encoding="utf-8")
    result = (ROOT / "references" / "result-contract.md").read_text(encoding="utf-8")

    required_headings = ("## description", "## 前置条件", "## 主流程", "## 异常处理", "## Gotchas", "## 输出")
    missing_headings = [heading for heading in required_headings if heading not in skill]
    if missing_headings:
        raise SystemExit("missing SKILL.md headings: " + ", ".join(missing_headings))
    if not skill.startswith("---\n") or "name: code-graph-admin" not in skill:
        raise SystemExit("invalid YAML frontmatter")
    for tool in ALLOWED_TOOLS:
        if f"`{tool}`" not in skill or f"`{tool}`" not in contract:
            raise SystemExit(f"missing registered Tool reference: {tool}")
    for field in ("repository_id", "target_commit", "unsupported", "truncated", "error", "retryable"):
        if field not in skill + workflow + contract + result:
            raise SystemExit(f"missing contract field or state: {field}")
    for boundary in ("快照删除", "快照切换", "健康检查", "JSON/CSV 导出", "stale 映射清理"):
        if boundary not in workflow or "unsupported" not in workflow:
            raise SystemExit(f"missing unsupported boundary: {boundary}")
    print("code-graph-admin Skill structure and contract checks passed")


if __name__ == "__main__":
    main()
