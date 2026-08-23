from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
REQUIRED = (
    "SKILL.md", "function/workflow.md", "references/mcp-tool-contract.md",
    "references/result-contract.md", "scripts/validate_skill_structure.py",
)
CONTROL_TOOLS = ("update", "detect_conflicts", "check_coverage", "publish", "job", "status")
READ_TOOLS = ("code_facts_validate", "edge_validate", "node_semantic_validate", "graph_context_get", "node_batch_get", "evidence_batch_get", "semantic_fts_rebuild")
FORBIDDEN = ("sqlite3.connect", "Store", "Handler", "git commit", "git diff", "git status")


def validate():
    for relative in REQUIRED:
        if not (ROOT / relative).is_file():
            raise SystemExit(f"missing required file: {relative}")
    text = "\n".join((ROOT / relative).read_text(encoding="utf-8") for relative in REQUIRED[:4])
    for tool in CONTROL_TOOLS + READ_TOOLS:
        if f"`{tool}`" not in text:
            raise SystemExit(f"missing permitted tool: {tool}")
    for forbidden in FORBIDDEN:
        if forbidden in text:
            raise SystemExit(f"forbidden implementation detail: {forbidden}")


if __name__ == "__main__":
    validate()
    print("code-graph-sync structure valid (5 required files)")
