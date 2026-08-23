from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def test_eval_skill_has_required_contract_files():
    for relative in (
        "SKILL.md", "function/run-evaluation.md", "references/golden-set-contract.md",
        "references/evaluation-result-contract.md", "references/threshold-policy.md",
        "scripts/run_eval.py", "scripts/validate_eval_result.py",
    ):
        assert (ROOT / relative).is_file(), relative


def test_eval_skill_is_black_box_and_does_not_access_storage():
    text = (ROOT / "SKILL.md").read_text(encoding="utf-8")
    assert "black-box" in text
    assert "search" in text and "query" in text and "confirm" in text
    assert "SQLite" not in text and "Store" not in text
