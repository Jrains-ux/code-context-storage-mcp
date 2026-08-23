import json
import re
import sys
from pathlib import Path


COMMIT = re.compile(r"^[0-9a-fA-F]{40}$")
STATUSES = {"completed", "partial", "needs_user_selection", "failed"}
DOC_STATUSES = {"completed", "partial", "candidate", "failed"}


def validate(data: dict) -> list[str]:
    errors = []
    for field in ("run_id", "repository_id", "target_commit", "owner_skill", "stage", "status", "confidence", "documents", "evidence_refs", "failures", "truncated", "next_action"):
        if field not in data:
            errors.append(f"MISSING_{field.upper()}")
    if data.get("owner_skill") != "code-graph-knowledge": errors.append("OWNER_SKILL_MISMATCH")
    if not COMMIT.fullmatch(str(data.get("target_commit", ""))): errors.append("INVALID_TARGET_COMMIT")
    if data.get("status") not in STATUSES: errors.append("INVALID_STATUS")
    for index, doc in enumerate(data.get("documents", [])):
        prefix = f"DOCUMENT_{index}"
        for field in ("document_id", "scope_id", "relative_path", "format", "content", "status", "confidence", "evidence_refs"):
            if field not in doc: errors.append(f"{prefix}_MISSING_{field.upper()}")
        path = str(doc.get("relative_path", ""))
        if Path(path).is_absolute() or path.startswith(("/", "\\", "../", "..\\")) or "..\\" in path or "/.." in path or (len(path) > 1 and path[1] == ":"): errors.append(f"{prefix}_INVALID_PATH")
        if doc.get("status") not in DOC_STATUSES: errors.append(f"{prefix}_INVALID_STATUS")
        if doc.get("status") == "completed" and not doc.get("evidence_refs"): errors.append(f"{prefix}_EVIDENCE_REQUIRED")
        content = str(doc.get("content", ""))
        if re.search(r"status\s*:\s*confirmed", content, re.I) and doc.get("confidence") in {"candidate", "ai_inferred"}:
            errors.append(f"{prefix}_CANDIDATE_ESCALATED")
    if data.get("status") == "partial" and not data.get("truncated") and not data.get("failures"): errors.append("PARTIAL_REASON_REQUIRED")
    if data.get("truncated") and not any(f.get("code") in {"TRUNCATED", "BUDGET_EXCEEDED"} for f in data.get("failures", []) if isinstance(f, dict)):
        errors.append("TRUNCATION_REASON_REQUIRED")
    for index, failure in enumerate(data.get("failures", [])):
        for field in ("code", "message", "retryable", "details"): 
            if field not in failure: errors.append(f"FAILURE_{index}_MISSING_{field.upper()}")
    return errors


def main(argv: list[str]) -> int:
    if len(argv) != 2:
        print("USAGE: validate_output.py result.json")
        return 2
    try:
        data = json.loads(Path(argv[1]).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        print("INVALID_JSON")
        return 1
    errors = validate(data)
    if errors:
        print("\n".join(errors))
        return 1
    print("VALID")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
