import json
import subprocess
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
VALIDATOR = ROOT / "scripts" / "validate_artifacts.py"


def write_json(path, payload):
    path.write_text(json.dumps(payload), encoding="utf-8")
    return path


def write_valid_artifacts(tmp_path):
    identity = {"run_id": "run-1", "repository_id": "repo-1", "target_commit": "a" * 40}
    paths = {}
    paths["run_manifest"] = write_json(tmp_path / "run.json", {**identity, "max_retries": 5, "max_active_agents": 1})
    paths["candidates"] = write_json(tmp_path / "candidates.json", {**identity, "candidates": []})
    paths["concepts"] = write_json(tmp_path / "concepts.json", {
        **identity,
        "scopes": [{"scope_id": "scope-1"}],
        "domains": [{"domain_id": "domain-1", "scope_id": "scope-1"}],
        "concepts": [{"concept_id": "concept-1", "domain_id": "domain-1"}],
    })
    paths["contexts"] = write_json(tmp_path / "contexts.json", {
        **identity, "contexts": [{"context_id": "context-1", "concept_id": "concept-1"}]
    })
    source_plan_path = tmp_path / "business-mining" / "tasks" / "task-1" / "source-read-plan.json"
    source_plan_path.parent.mkdir(parents=True)
    paths["source_read_plan"] = write_json(source_plan_path, {
        **identity,
        "task_id": "task-1",
        "files": [{
            "file_path": "src/main/java/example/OrderService.java",
            "module_id": "order-module",
            "reason": "mapping-step-or-call-site",
            "line_ranges": [{"start_line": 1, "end_line": 20}],
            "read_status": "completed",
            "read_at": "2026-08-22T10:00:00Z",
            "investigation_id": "investigation-1",
        }],
    })
    paths["investigations"] = write_json(tmp_path / "investigation.json", {
        **identity,
        "investigation_id": "investigation-1",
        "task_id": "task-1",
        "module_id": "order-module",
        "file_path": "src/main/java/example/OrderService.java",
        "reason": "mapping-step-or-call-site",
        "line_ranges": [{"start_line": 1, "end_line": 20}],
        "observed_facts": ["The entry delegates to the service."],
        "evidence_refs": ["evidence-1"],
        "affected_concept_ids": ["concept-1"],
        "affected_context_ids": ["context-1"],
        "read_status": "completed",
        "read_at": "2026-08-22T10:00:00Z",
        "source_read_command": "git show " + ("a" * 40) + ":src/main/java/example/OrderService.java",
    })
    paths["mappings"] = write_json(tmp_path / "mappings.json", {
        **identity,
        "mappings": [{
            "mapping_id": "mapping-1", "biz_id": "biz-1", "scope_id": "scope-1", "domain_id": "domain-1",
            "concept_id": "concept-1", "context_id": "context-1", "document_type": "flow", "title": "Close order",
            "requirement": "Close unpaid orders", "summary": "Closes an unpaid order.", "preconditions": [],
            "trigger": {"evidence_refs": ["evidence-1"]},
            "steps": [{"step_id": "step-1", "order": 1, "step_type": "trigger", "summary": "Receive timeout",
                       "node_ids": ["node-1"], "edge_ids": ["edge-1"], "depends_on": [],
                       "evidence_refs": ["evidence-1"], "source_read_refs": ["investigation-1"]}],
            "state_changes": [], "data_changes": [], "side_effects": [],
            "nodes": [{"node_id": "node-1", "step_ids": ["step-1"]}],
            "edges": [{"edge_id": "edge-1", "step_ids": ["step-1"]}],
            "evidence_refs": ["evidence-1"], "status": "candidate", "source": "ai_inferred",
            "confidence": 0.8, "confirmed_by": None, "created_at": "2026-08-22T10:00:00Z",
            "updated_at": "2026-08-22T10:00:00Z", "stale_reason": None,
        }],
    })
    return paths


def run_validator(paths):
    command = [sys.executable, str(VALIDATOR)]
    for key in ("run_manifest", "candidates", "concepts", "contexts", "mappings", "source_read_plan"):
        command.extend(["--" + key.replace("_", "-"), str(paths[key])])
    command.extend(["--investigations", str(paths["investigations"])])
    return subprocess.run(command, capture_output=True, text=True, check=False)


def test_mapping_step_requires_completed_source_read(tmp_path):
    paths = write_valid_artifacts(tmp_path)
    plan = json.loads(paths["source_read_plan"].read_text(encoding="utf-8"))
    plan["files"][0]["read_status"] = "pending"
    paths["source_read_plan"].write_text(json.dumps(plan), encoding="utf-8")
    result = run_validator(paths)
    assert result.returncode == 1
    assert "source_read_plan: unread file" in result.stdout


def test_validator_rejects_non_derived_indexes_and_unknown_source_read(tmp_path):
    paths = write_valid_artifacts(tmp_path)
    mapping = json.loads(paths["mappings"].read_text(encoding="utf-8"))
    mapping["mappings"][0]["nodes"] = [{"node_id": "unrelated", "step_ids": ["step-1"]}]
    mapping["mappings"][0]["steps"][0]["source_read_refs"] = ["missing-investigation"]
    paths["mappings"].write_text(json.dumps(mapping), encoding="utf-8")
    result = run_validator(paths)
    assert result.returncode == 1
    assert "derived node index" in result.stdout
    assert "unknown source investigation" in result.stdout


def test_validator_rejects_worktree_source_read(tmp_path):
    paths = write_valid_artifacts(tmp_path)
    investigation = json.loads(paths["investigations"].read_text(encoding="utf-8"))
    investigation["source_read_command"] = "Get-Content src/main/java/example/OrderService.java"
    paths["investigations"].write_text(json.dumps(investigation), encoding="utf-8")
    result = run_validator(paths)
    assert result.returncode == 1
    assert "source read must use git show" in result.stdout
