from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
REQUIRED = (
    "SKILL.md",
    "function/query-code-context.md",
    "references/mcp-tool-contract.md",
    "references/result-contract.md",
    "scripts/validate_skill_structure.py",
)
READ_TOOLS = ("semantic_term_search", "search_nodes", "traverse_graph", "find_paths", "analyze_impact", "code_context_get", "business_directory_get", "business_context_list", "business_mapping_list", "node_batch_get", "graph_context_get", "evidence_batch_get")
FORBIDDEN = ("code_facts_commit", "edge_batch_upsert", "node_semantic_batch_upsert", "business_mappings_batch_upsert")


def validate():
    for relative in REQUIRED:
        if not (ROOT / relative).is_file():
            raise SystemExit(f"missing required file: {relative}")
    text = (ROOT / "SKILL.md").read_text(encoding="utf-8")
    for tool in READ_TOOLS:
        if f"`{tool}`" not in text:
            raise SystemExit(f"missing read tool: {tool}")
    for tool in FORBIDDEN:
        if f"`{tool}`" in text:
            raise SystemExit(f"forbidden write tool: {tool}")
    if "sqlite3.connect" in text or "SELECT " in text:
        raise SystemExit("direct storage access is forbidden")


if __name__ == "__main__":
    validate()
    print("code-graph-query structure valid")
