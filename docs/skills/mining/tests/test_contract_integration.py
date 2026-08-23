import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from validate_run_manifest import validate


def completed_run():
    return json.loads((ROOT / "tests" / "sample-run.json").read_text(encoding="utf-8"))


def test_completed_cross_skill_fixture_has_one_owner_and_one_commit():
    doc = completed_run()
    assert validate(doc) == []
    assert doc["bootstrap"]["global_manifest"].startswith("bootstrap/")
    assert all(module["manifest_path"].startswith("code-mining/") for module in doc["code_mining"]["modules"])
    assert doc["business_mining"]["run_manifest_path"].startswith("business-mining/")
    assert len(doc["code_mining"]["modules"]) == 2
    assert doc["business_mining"]["task_paths"] == ["business-mining/tasks/order-payment-flow/manifest.json"]


def test_failed_required_code_module_blocks_business_mining():
    doc = completed_run()
    doc["status"] = "blocked"
    doc["code_mining"]["modules"][1]["status"] = "failed"
    doc["business_mining"]["status"] = "blocked"
    assert validate(doc) == []
    doc["business_mining"]["status"] = "running"
    assert any("before all required Code Mining modules" in error for error in validate(doc))


def test_resume_rules_and_business_failure_cannot_complete():
    doc = completed_run()
    doc["mode"] = "resume"
    doc["resume_of"] = {"run_id": doc["run_id"], "target_commit": doc["target_commit"]}
    assert validate(doc) == []
    doc["resume_of"]["target_commit"] = "f" * 40
    assert any("resume records" in error for error in validate(doc))
    doc = completed_run()
    doc["business_mining"]["status"] = "failed"
    assert any("completed run" in error for error in validate(doc))


def test_commit_mismatch_fails_before_dispatch():
    doc = completed_run()
    doc["target_commit"] = "not-a-sha"
    assert any("full lowercase SHA" in error for error in validate(doc))
