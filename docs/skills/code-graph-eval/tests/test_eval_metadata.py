import json
import subprocess
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def test_valid_result_is_accepted_by_validator():
    result = ROOT / "tests" / "fixtures" / "valid-result.json"
    completed = subprocess.run([sys.executable, str(ROOT / "scripts" / "validate_eval_result.py"), str(result)], text=True, capture_output=True)
    assert completed.returncode == 0, completed.stderr


def test_golden_case_binds_repository_commit_and_tool_version():
    golden = json.loads((ROOT / "tests" / "fixtures" / "minimal-golden.json").read_text(encoding="utf-8"))
    case = golden["cases"][0]
    assert all(case[key] for key in ("case_id", "repository_id", "target_commit", "tool_version", "operation"))
