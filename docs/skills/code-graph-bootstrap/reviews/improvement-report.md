# Improvement Report: code-graph-bootstrap

Date: 2026-08-22. Iteration: 1/3.

## Change

Replaced PowerShell validation scripts with Python 3 standard-library scripts to remove the platform-specific `pwsh`/PowerShell dependency.

| Item | Before | After | Result |
| --- | --- | --- | --- |
| Manifest validator | `scripts/validate_manifests.ps1` | `scripts/validate_manifests.py` | Pass |
| Skill structure validator | `scripts/validate_skill_structure.ps1` | `scripts/validate_skill_structure.py` | Pass |
| Invocation | `powershell -File ...` | `python ...` | Pass |
| Runtime dependency | Windows PowerShell behavior | Python 3 standard library | Cross-platform |

## Regression Validation

```powershell
python scripts/validate_skill_structure.py
python scripts/validate_manifests.py --run-directory tests/valid-run
```

Both commands completed with exit code `0`. The resulting `tests/valid-run/manifest-validation-report.json` contains `valid: true`, one module, one file, and no errors.

## Remaining Constraint

The execution host must provide a Python 3 interpreter accessible as `python`, or the caller must invoke the scripts with the interpreter's explicit path.
