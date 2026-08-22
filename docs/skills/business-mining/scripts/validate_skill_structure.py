from pathlib import Path
import json
import sys

root = Path(__file__).resolve().parents[1]
required = [
    "SKILL.md", "function/mine-business.md", "references/input-contract.md", "references/mcp-tool-contract.md", "references/mcp-parameter-contract.json", "references/mcp-usage.md",
    "templates/run-manifest.json", "templates/module-manifest.json", "templates/task-manifest.json",
    "templates/business-candidates.json", "templates/concepts.json", "templates/contexts.json",
    "templates/mappings.json", "templates/coverage-report.json", "templates/process-log.md",
    "templates/source-read-plan.json", "templates/source-investigation.json",
    "scripts/validate_artifacts.py", "scripts/run_mcp_tool.py",
    "tests/test_validate_artifacts.py", "tests/test_real_mcp_tool_adapter.py"
]
errors = [f"missing: {p}" for p in required if not (root / p).is_file()]
for p in required:
    if p.endswith(".json") and (root / p).is_file():
        try:
            json.loads((root / p).read_text(encoding="utf-8"))
        except Exception as exc:
            errors.append(f"invalid json {p}: {exc}")
for marker in ("name: business-mining", "## Scope", "## Routing", "## Required Resources", "## Hard Rules", "## Gotchas"):
    if marker not in (root / "SKILL.md").read_text(encoding="utf-8"):
        errors.append(f"missing marker: {marker}")
if errors:
    print("\n".join(errors))
    sys.exit(1)
print(f"business-mining structure valid ({len(required)} required files)")
