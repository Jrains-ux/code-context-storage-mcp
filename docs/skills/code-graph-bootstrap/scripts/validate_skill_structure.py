#!/usr/bin/env python3
"""Validate required local resources and references in this skill."""

from __future__ import annotations

import sys
from pathlib import Path


def main() -> int:
    skill_root = Path(__file__).resolve().parent.parent
    required = (
        "SKILL.md",
        "function/bootstrap.md",
        "function/setting_up.md",
        "templates/global-manifest.json",
        "templates/module-manifest.json",
        "templates/node-rules.json",
        "references/manifest-contract.md",
        "references/node-rule-contract.md",
        "scripts/validate_manifests.py",
        "scripts/validate_node_rules.py",
    )
    errors = [f"Missing required file: {item}" for item in required if not (skill_root / item).is_file()]
    skill_path = skill_root / "SKILL.md"
    if skill_path.is_file():
        text = skill_path.read_text(encoding="utf-8")
        for heading in ("# Code Graph Bootstrap", "## Scope", "## Shared Contract", "## Routing", "## Gotchas"):
            if heading not in text:
                errors.append(f"Missing heading: {heading}")
        for reference in required[1:]:
            if reference not in text:
                errors.append(f"Missing local reference: {reference}")
    if errors:
        print("\n".join(f"ERROR: {error}" for error in errors), file=sys.stderr)
        return 1
    print(f"Skill structure validation passed: {skill_root}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
