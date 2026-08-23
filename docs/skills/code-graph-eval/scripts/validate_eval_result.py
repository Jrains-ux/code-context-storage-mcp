import json
import sys
from pathlib import Path


REQUIRED = {"evaluation_id", "config_version", "golden_set_version", "baseline_version", "tool_version", "cases", "metrics", "thresholds", "failed_cases", "report_path", "status"}


def validate(result):
    missing = sorted(REQUIRED - set(result))
    if missing:
        return [f"missing result fields: {', '.join(missing)}"]
    errors = []
    if result["status"] not in {"passed", "failed", "degraded"}:
        errors.append("invalid status")
    failed_ids = {item.get("case_id") for item in result["failed_cases"]}
    for case in result["cases"]:
        for key in ("case_id", "repository_id", "target_commit", "tool_name", "operation", "status"):
            if not case.get(key): errors.append(f"case missing {key}")
        if case.get("target_commit") != case.get("requested_target_commit", case.get("target_commit")):
            errors.append(f"case {case.get('case_id')} crosses target_commit")
        if case.get("operation") == "confirm" and case.get("status") == "passed":
            if not case.get("actor") or not case.get("evidence_refs") or not case.get("cas"):
                errors.append(f"confirm case {case.get('case_id')} lacks confirmation evidence")
    if result["status"] == "passed" and failed_ids:
        errors.append("passed result contains failed_cases")
    if result.get("cost_metrics_complete") and any("token_cost" not in case for case in result["cases"]):
        errors.append("complete cost metrics require token_cost per case")
    return errors


def main(argv=None):
    path = Path((argv or sys.argv[1:])[0])
    errors = validate(json.loads(path.read_text(encoding="utf-8")))
    if errors:
        print(json.dumps({"valid": False, "errors": errors}))
        return 1
    print(json.dumps({"valid": True, "path": str(path)}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
