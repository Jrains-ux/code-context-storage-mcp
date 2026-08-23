from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
READ_TOOLS = (
    "business_directory_get",
    "business_context_list",
    "business_mapping_list",
    "semantic_term_search",
    "node_batch_get",
    "graph_context_get",
    "evidence_batch_get",
)
REQUIRED = (
    "SKILL.md",
    "references/mcp-tool-contract.md",
    "references/output-contract.md",
    "function/business.md",
    "function/technical.md",
)


def test_required_skill_files_and_contract_fields_exist():
    for relative in REQUIRED:
        assert (ROOT / relative).is_file(), relative
    text = (ROOT / "SKILL.md").read_text(encoding="utf-8")
    for tool in READ_TOOLS:
        assert f"`{tool}`" in text
    for field in ("repository_id", "target_commit", "truncated", "evidence_refs"):
        assert f"`{field}`" in text


def test_skill_has_two_routes_and_forbids_direct_storage_or_writes():
    text = "\n".join((ROOT / name).read_text(encoding="utf-8") for name in ("SKILL.md", "function/business.md", "function/technical.md"))
    for forbidden in ("code_facts_commit", "edge_batch_upsert", "node_semantic_batch_upsert", "business_mappings_batch_upsert", "sqlite3.connect", "SELECT "):
        assert forbidden not in text


def test_self_contained_templates_exist_with_shared_metadata():
    business = (ROOT / "templates").glob("business/*.md")
    technical = (ROOT / "templates").glob("technical/*.md")
    assert len(list(business)) == 4
    assert len(list(technical)) == 6
    for path in list((ROOT / "templates").glob("business/*.md")) + list((ROOT / "templates").glob("technical/*.md")):
        text = path.read_text(encoding="utf-8")
        for field in ("document_id", "repository_id", "target_commit", "scope_id", "status", "confidence", "evidence_refs"):
            assert field in text, path
    for relative in ("templates/run-manifest.json", "templates/process-log.md", "templates/coverage-report.json"):
        assert (ROOT / relative).is_file(), relative


def test_templates_are_owned_by_this_skill():
    text = "\n".join(path.read_text(encoding="utf-8") for path in (ROOT / "templates").rglob("*" ) if path.is_file())
    assert "E:/" not in text and "C:/" not in text
    assert "sqlite" not in text.lower()


def test_business_and_technical_routes_are_explicit():
    business = (ROOT / "function/business.md").read_text(encoding="utf-8")
    technical = (ROOT / "function/technical.md").read_text(encoding="utf-8")
    assert "business_directory_get -> business_context_list -> business_mapping_list -> semantic_term_search -> node_batch_get -> graph_context_get -> evidence_batch_get" in business
    assert "business_directory_get -> semantic_term_search -> node_batch_get -> graph_context_get -> evidence_batch_get" in technical
    for output in ("overview.md", "business_rules.md", "tech_impl.md", "test_cases.md"):
        assert output in business
    for output in ("architecture.md", "data_model.md", "api_interface.md", "service_dependency.md", "performance.md", "error_handling.md"):
        assert output in technical
