from pathlib import Path
import re
import sys


ROOT = Path(__file__).resolve().parents[1]
REQUIRED = (
    "SKILL.md", "function/business.md", "function/technical.md",
    "references/mcp-tool-contract.md", "references/output-contract.md",
)
READ_TOOLS = ("business_directory_get", "business_context_list", "business_mapping_list", "semantic_term_search", "node_batch_get", "graph_context_get", "evidence_batch_get")
FORBIDDEN = ("code_facts_commit", "edge_batch_upsert", "node_semantic_batch_upsert", "business_mappings_batch_upsert", "sqlite3", "SELECT ", "Store", "Handler", "migration")


def validate(root: Path = ROOT) -> list[str]:
    errors = [f"missing required file: {p}" for p in REQUIRED if not (root / p).is_file()]
    for path in root.rglob("*.md"):
        text = path.read_text(encoding="utf-8")
        if path.name == "SKILL.md" and (not text.startswith("---\n") or "name: code-graph-knowledge" not in text or "version: 1.0.0" not in text):
            errors.append("invalid SKILL front matter")
        for tool in READ_TOOLS:
            if path.name == "SKILL.md" and f"`{tool}`" not in text:
                errors.append(f"missing read tool: {tool}")
        for forbidden in FORBIDDEN:
            if forbidden in text:
                errors.append(f"forbidden boundary reference: {forbidden} ({path})")
    for path in (root / "templates").rglob("*"):
        if path.is_file() and not path.is_relative_to(root):
            errors.append(f"template outside skill root: {path}")
    return errors


if __name__ == "__main__":
    problems = validate()
    if problems:
        print("\n".join(problems))
        raise SystemExit(1)
    print("code-graph-knowledge structure valid")
