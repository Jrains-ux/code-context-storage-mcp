import copy
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from validate_run_manifest import validate

def sample(): return json.loads((ROOT / "tests" / "sample-run.json").read_text(encoding="utf-8"))
def test_valid_completed_run(): assert validate(sample()) == []
def test_failed_code_module_blocks_business_start():
    doc = sample(); doc["status"] = "blocked"; doc["code_mining"]["modules"][1]["status"] = "failed"; doc["business_mining"]["status"] = "blocked"; assert validate(doc) == []
def test_commit_must_be_full_sha():
    doc = sample(); doc["target_commit"] = "short"; assert any("full lowercase SHA" in error for error in validate(doc))
def test_rejects_ownership_violation():
    doc = sample(); doc["bootstrap"]["global_manifest"] = "mining/global-manifest.json"; assert any("outside owning" in error for error in validate(doc))
def test_rejects_business_before_code_completion():
    doc = sample(); doc["status"] = "business_mining_running"; doc["code_mining"]["modules"][0]["status"] = "running"; doc["business_mining"]["status"] = "running"; assert any("before all" in error for error in validate(doc))
def test_resume_must_retain_identity():
    doc = sample(); doc["mode"] = "resume"; doc["resume_of"] = {"run_id":"other","target_commit":doc["target_commit"]}; assert any("resume records" in error for error in validate(doc))
