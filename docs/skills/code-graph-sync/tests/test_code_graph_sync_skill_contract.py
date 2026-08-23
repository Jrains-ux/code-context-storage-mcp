from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def test_skill_contract_files_exist():
    for relative in (
        "SKILL.md", "function/workflow.md", "references/mcp-tool-contract.md",
        "references/result-contract.md", "scripts/validate_skill_structure.py",
    ):
        assert (ROOT / relative).is_file()


def test_skill_only_mentions_registered_control_and_fact_tools():
    text = (ROOT / "SKILL.md").read_text(encoding="utf-8")
    for tool in ("update", "detect_conflicts", "check_coverage", "publish", "job", "status", "code_facts_validate", "graph_context_get", "evidence_batch_get"):
        assert f"`{tool}`" in text
    for forbidden in ("sqlite3.connect", "Store", "Handler", "git commit", "git diff"):
        assert forbidden not in text
