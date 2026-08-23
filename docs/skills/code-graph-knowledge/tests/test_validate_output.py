import json
from pathlib import Path
import subprocess
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts.validate_output import validate


COMMIT = "a" * 40


def result(**overrides):
    value = {"run_id": "r", "repository_id": "repo", "target_commit": COMMIT, "owner_skill": "code-graph-knowledge", "stage": "business", "status": "completed", "confidence": "confirmed", "documents": [], "evidence_refs": ["ev"], "failures": [], "truncated": False, "next_action": "return_to_caller"}
    value.update(overrides)
    return value


def doc(**overrides):
    value = {"document_id": "d", "scope_id": "s", "relative_path": "knowledge/x.md", "format": "markdown", "content": "claim", "status": "completed", "confidence": "confirmed", "evidence_refs": ["ev"]}
    value.update(overrides)
    return value


def test_valid_result():
    assert validate(result(documents=[doc()])) == []


def test_completed_claim_requires_evidence():
    assert "DOCUMENT_0_EVIDENCE_REQUIRED" in validate(result(documents=[doc(evidence_refs=[])]))


def test_candidate_cannot_be_confirmed():
    assert "DOCUMENT_0_CANDIDATE_ESCALATED" in validate(result(documents=[doc(confidence="candidate", content="status: confirmed")]))


def test_partial_requires_visible_truncation_or_failure():
    assert "PARTIAL_REASON_REQUIRED" in validate(result(status="partial"))
    assert "TRUNCATION_REASON_REQUIRED" in validate(result(status="partial", truncated=True))


def test_manifest_required_fields_and_stable_exit_code(tmp_path):
    path = tmp_path / "result.json"
    path.write_text(json.dumps(result(documents=[doc(relative_path="/escape.md")])), encoding="utf-8")
    completed = subprocess.run([sys.executable, "docs/skills/code-graph-knowledge/scripts/validate_output.py", str(path)], capture_output=True, text=True)
    assert completed.returncode == 1
    assert "DOCUMENT_0_INVALID_PATH" in completed.stdout
