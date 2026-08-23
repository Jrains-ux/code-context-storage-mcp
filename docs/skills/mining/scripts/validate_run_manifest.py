#!/usr/bin/env python3
"""Validate the durable cross-Skill Mining run contract."""
import argparse
import json
import re
import sys
from pathlib import Path

SHA = re.compile(r"^[0-9a-f]{40}$")
STATES = {"pending", "bootstrap_validated", "code_mining_running", "code_mining_completed", "business_mining_running", "completed", "failed", "blocked"}
MODULE_STATES = {"pending", "running", "completed", "failed", "blocked"}
ROOTS = {"bootstrap": "bootstrap/", "code_mining": "code-mining/", "business_mining": "business-mining/"}
REQUIRED = {"run_id", "repository_id", "target_commit", "owner_skill", "mode", "status", "bootstrap", "code_mining", "business_mining"}

def validate(doc):
    errors = []
    missing = REQUIRED - set(doc)
    if missing: errors.append("missing required fields: " + ", ".join(sorted(missing)))
    if doc.get("owner_skill") != "mining": errors.append("owner_skill must be mining")
    if doc.get("mode") not in {"full", "code_only", "business_only", "resume"}: errors.append("invalid mode")
    if doc.get("status") not in STATES: errors.append("invalid run status")
    if not isinstance(doc.get("target_commit"), str) or not SHA.fullmatch(doc.get("target_commit", "")): errors.append("target_commit must be a full lowercase SHA")
    if not doc.get("run_id") or not doc.get("repository_id"): errors.append("run_id and repository_id are required")
    if doc.get("max_retries", 5) < 0: errors.append("max_retries must be non-negative")
    bootstrap = doc.get("bootstrap", {})
    code = doc.get("code_mining", {})
    business = doc.get("business_mining", {})
    for section, key in ((bootstrap, "global_manifest"), (bootstrap, "node_rules"), (business, "run_manifest_path")):
        if not isinstance(section.get(key), str): errors.append(f"missing artifact path: {key}")
    paths = [(bootstrap.get("global_manifest"), "bootstrap"), (bootstrap.get("node_rules"), "bootstrap"), (business.get("run_manifest_path"), "business_mining")]
    for module in code.get("modules", []):
        if module.get("status") not in MODULE_STATES: errors.append(f"unknown module status: {module.get('module_id')}")
        paths.extend([(module.get("manifest_path"), "code_mining"), (module.get("coverage_path"), "code_mining")])
    paths.extend((path, "business_mining") for path in business.get("task_paths", []))
    for path, owner in paths:
        if not isinstance(path, str) or not path.startswith(ROOTS[owner]): errors.append(f"artifact path outside owning Skill directory: {path}")
    required_modules = code.get("modules", [])
    all_complete = bool(required_modules) and all(m.get("status") == "completed" for m in required_modules)
    if business.get("status") == "running" and not all_complete: errors.append("business_mining running before all required Code Mining modules completed")
    if business.get("status") == "completed" and not all_complete: errors.append("business_mining completed before all required Code Mining modules completed")
    if doc.get("mode") == "business_only" and not all_complete: errors.append("business_only requires completed Code Mining modules")
    if doc.get("status") == "business_mining_running" and not all_complete: errors.append("business_mining_running requires completed Code Mining modules")
    if doc.get("status") == "completed" and (not all_complete or business.get("status") != "completed"): errors.append("completed run requires completed required stages")
    if doc.get("status") == "code_mining_running" and bootstrap.get("status") != "validated": errors.append("code_mining_running requires validated Bootstrap")
    resume = doc.get("resume_of")
    if resume is not None and (not isinstance(resume, dict) or resume.get("run_id") != doc.get("run_id") or resume.get("target_commit") != doc.get("target_commit")):
        errors.append("resume records must retain run_id and target_commit")
    return errors

def main():
    parser = argparse.ArgumentParser(); parser.add_argument("--run-manifest", required=True); args = parser.parse_args()
    try: doc = json.loads(Path(args.run_manifest).read_text(encoding="utf-8"))
    except Exception as exc: print(f"cannot read run manifest: {exc}", file=sys.stderr); return 1
    errors = validate(doc)
    if errors: print("\n".join("ERROR: " + error for error in errors), file=sys.stderr); return 1
    print("mining run manifest valid"); return 0
if __name__ == "__main__": raise SystemExit(main())
