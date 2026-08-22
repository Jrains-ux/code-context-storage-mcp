#!/usr/bin/env python3
"""Validate the two-level Manifest contract with Python's standard library."""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

SHA1_RE = re.compile(r"^[0-9a-fA-F]{40}$")
SHA256_RE = re.compile(r"^[0-9a-fA-F]{64}$")
MANIFEST_PATH_RE = re.compile(r"^modules/[^/]+/manifest\.json$")
VALID_STATUSES = {"pending", "completed", "failed"}


def read_json(path: Path, errors: list[str]) -> dict[str, Any] | None:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        errors.append(f"Invalid JSON: {path} ({exc})")
        return None
    if not isinstance(value, dict):
        errors.append(f"JSON root must be an object: {path}")
        return None
    return value


def expected_status(files: list[dict[str, Any]]) -> str:
    if any(file.get("status") == "failed" for file in files):
        return "failed"
    if any(file.get("status") != "completed" for file in files):
        return "pending"
    return "completed"


def validate(run_directory: Path) -> tuple[dict[str, Any], int]:
    errors: list[str] = []
    run_root = run_directory.resolve()
    global_path = run_root / "global-manifest.json"
    if not global_path.is_file():
        return {
            "valid": False,
            "run_directory": str(run_root),
            "modules": 0,
            "files": 0,
            "errors": [f"Missing global manifest: {global_path}"],
        }, 1

    global_manifest = read_json(global_path, errors)
    if global_manifest is None:
        return {
            "valid": False,
            "run_directory": str(run_root),
            "modules": 0,
            "files": 0,
            "errors": errors,
        }, 1

    for field in ("repository_path", "source_ref", "target_commit", "status"):
        if not isinstance(global_manifest.get(field), str) or not global_manifest[field].strip():
            errors.append(f"Global manifest missing {field}")
    if "files" in global_manifest:
        errors.append("Global manifest must not contain files.")
    if not SHA1_RE.fullmatch(str(global_manifest.get("target_commit", ""))):
        errors.append("Global target_commit must be a 40-character SHA.")
    if global_manifest.get("status") not in VALID_STATUSES:
        errors.append("Invalid global status.")

    modules = global_manifest.get("modules")
    if not isinstance(modules, list) or not modules:
        errors.append("Global manifest must contain at least one module.")
        modules = []

    module_ids: set[str] = set()
    all_files: set[str] = set()
    module_statuses: list[str] = []
    for module in modules:
        if not isinstance(module, dict):
            errors.append("Module entry must be an object.")
            continue
        for field in ("module_id", "path", "manifest_path", "status"):
            if not isinstance(module.get(field), str) or not module[field].strip():
                errors.append(f"Module entry missing {field}")
        module_id = str(module.get("module_id", ""))
        if module_id in module_ids:
            errors.append(f"Duplicate module_id: {module_id}")
        module_ids.add(module_id)
        if module.get("status") not in VALID_STATUSES:
            errors.append(f"Invalid module status: {module_id}")
        manifest_path_text = str(module.get("manifest_path", ""))
        if not MANIFEST_PATH_RE.fullmatch(manifest_path_text):
            errors.append(f"Invalid manifest_path: {manifest_path_text}")
            continue
        module_path = run_root / Path(manifest_path_text)
        if not module_path.is_file():
            # Bootstrap's total-manifest handoff is valid before Code Mining
            # materializes the selected module's file manifest.
            module_statuses.append("pending")
            continue
        manifest = read_json(module_path, errors)
        if manifest is None:
            continue
        if manifest.get("module_id") != module.get("module_id"):
            errors.append(f"Module ID mismatch in {module_path}")
        if manifest.get("module_path") != module.get("path"):
            errors.append(f"Module path mismatch in {module_path}")
        if manifest.get("repository_path") != global_manifest.get("repository_path"):
            errors.append(f"Repository mismatch in {module_path}")
        if manifest.get("target_commit") != global_manifest.get("target_commit"):
            errors.append(f"Commit mismatch in {module_path}")
        if manifest.get("status") not in VALID_STATUSES:
            errors.append(f"Invalid manifest status in {module_path}")
        files = manifest.get("files")
        if not isinstance(files, list) or not files:
            errors.append(f"Module has no files: {module_path}")
            files = []
        for file in files:
            if not isinstance(file, dict):
                errors.append(f"File entry in {module_path} must be an object.")
                continue
            for field in ("path", "language", "content_hash", "status"):
                if not isinstance(file.get(field), str) or not file[field].strip():
                    errors.append(f"File in {module_path} missing {field}")
            file_path = str(file.get("path", ""))
            if Path(file_path).is_absolute() or re.match(r"^[A-Za-z]:", file_path):
                errors.append(f"File path must be repository-relative: {file_path}")
            if not SHA256_RE.fullmatch(str(file.get("content_hash", ""))):
                errors.append(f"Invalid content_hash: {file_path}")
            if file.get("status") not in VALID_STATUSES:
                errors.append(f"Invalid file status: {file_path}")
            failure_reason = file.get("failure_reason")
            if file.get("status") == "failed" and (not isinstance(failure_reason, str) or not failure_reason.strip()):
                errors.append(f"Failed file requires failure_reason: {file_path}")
            if file.get("status") != "failed" and failure_reason not in (None, ""):
                errors.append(f"Only failed files may have failure_reason: {file_path}")
            if file_path in all_files:
                errors.append(f"File owned by multiple modules: {file_path}")
            all_files.add(file_path)
        expected_module = expected_status(files)
        if manifest.get("status") != expected_module:
            errors.append(f"Module status mismatch for {module_id}: expected {expected_module}")
        if module.get("status") != expected_module:
            errors.append(f"Global module status mismatch for {module_id}: expected {expected_module}")
        module_statuses.append(expected_module)

    expected_global = "failed" if "failed" in module_statuses else "completed" if module_statuses and all(status == "completed" for status in module_statuses) else "pending"
    if global_manifest.get("status") != expected_global:
        errors.append(f"Global status mismatch: expected {expected_global}")
    report = {
        "valid": not errors,
        "run_directory": str(run_root),
        "modules": len(module_statuses),
        "files": len(all_files),
        "errors": errors,
    }
    (run_root / "manifest-validation-report.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    return report, 0 if not errors else 1


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-directory", required=True, type=Path)
    args = parser.parse_args()
    report, code = validate(args.run_directory)
    print(f"Manifest validation {'passed' if report['valid'] else 'failed'}. Report: {args.run_directory / 'manifest-validation-report.json'}")
    for error in report["errors"]:
        print(f"ERROR: {error}", file=sys.stderr)
    return code


if __name__ == "__main__":
    raise SystemExit(main())
