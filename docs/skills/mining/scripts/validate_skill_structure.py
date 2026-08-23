#!/usr/bin/env python3
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REQUIRED = ["SKILL.md", "function/run-mining.md", "templates/run-manifest.json", "templates/process-log.md", "templates/coverage-report.json", "scripts/validate_run_manifest.py", "scripts/validate_skill_structure.py", "tests/sample-run.json", "tests/test_validate_run_manifest.py"]
def main():
    errors = [f"missing: {item}" for item in REQUIRED if not (ROOT / item).is_file()]
    for item in ("templates/run-manifest.json", "templates/coverage-report.json", "tests/sample-run.json"):
        try: json.loads((ROOT / item).read_text(encoding="utf-8"))
        except Exception as exc: errors.append(f"invalid json {item}: {exc}")
    text = (ROOT / "SKILL.md").read_text(encoding="utf-8") if (ROOT / "SKILL.md").is_file() else ""
    for marker in ("name: mining", "# Mining", "## Scope", "## Routing", "## Required Resources", "## Hard Rules", "## Gotchas"):
        if marker not in text: errors.append(f"missing marker: {marker}")
    for reference in REQUIRED[1:6]:
        if reference not in text and reference != "scripts/validate_skill_structure.py": errors.append(f"missing local reference: {reference}")
    if errors: print("\n".join(errors), file=sys.stderr); return 1
    print("mining skill structure valid"); return 0
if __name__ == "__main__": raise SystemExit(main())
