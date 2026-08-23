import pytest
from code_context_storage_mcp.validators import ValidationError, validate_business_directory, validate_business_mapping
from test_business_tools import payload


def test_directory_rejects_invalid_concept_type():
    directory = {"scopes": [{"scope_id": "s", "repository_id": "r", "target_commit": "c", "name": "S", "summary": "S", "evidence_refs": ["ev"], "status": "candidate", "source": "ai_inferred"}], "domains": [{"domain_id": "d", "scope_id": "s", "repository_id": "r", "target_commit": "c", "name": "D", "summary": "D", "evidence_refs": ["ev"], "status": "candidate", "source": "ai_inferred"}], "concepts": [{"concept_id": "p", "domain_id": "d", "repository_id": "r", "target_commit": "c", "name": "P", "normalized_name": "p", "summary": "P", "type": "unknown", "aliases": [], "entry_rules": [], "evidence_refs": ["ev"], "status": "candidate", "source": "ai_inferred"}]}
    with pytest.raises(ValidationError, match="concept type"):
        validate_business_directory(directory, {"repository_id": "r", "target_commit": "c"}, {"ev"})


def test_directory_rejects_entry_rule_without_repository_and_path():
    rule = {"class_name_equals": "CloseService"}
    with pytest.raises(ValidationError, match="entry_rule.repository_name"):
        validate_business_directory({"scopes": [], "domains": [], "concepts": [{"concept_id": "p", "domain_id": "d", "repository_id": "r", "target_commit": "c", "name": "P", "normalized_name": "p", "summary": "P", "entry_rules": [rule], "evidence_refs": [], "status": "candidate", "source": "ai_inferred"}]}, {"repository_id": "r", "target_commit": "c"}, set())


def test_mapping_rejects_unknown_step_type():
    context, _, _, _, directory, contexts, valid_mapping, _ = payload()
    invalid = dict(valid_mapping)
    invalid["steps"] = [dict(valid_mapping["steps"][0])]
    invalid["steps"][0]["step_type"] = "side_effect_unknown"
    with pytest.raises(ValidationError, match="step_type"):
        validate_business_mapping(invalid, context, directory, contexts, {"n"}, {"e"}, {"ev"})
