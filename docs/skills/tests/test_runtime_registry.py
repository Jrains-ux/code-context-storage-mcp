import json
from pathlib import Path


EXPECTED_SKILLS = {
    "code-graph-bootstrap", "code-graph-sync", "code-graph-query", "code-mining",
    "code-graph-knowledge", "code-graph-eval", "code-graph-admin",
}


def test_runtime_registry_covers_skill_control_plane():
    registry = json.loads((Path(__file__).resolve().parents[1] / "runtime-registry.yaml").read_text(encoding="utf-8"))
    assert set(registry["skills"]) == EXPECTED_SKILLS
    for entry in registry["skills"].values():
        assert {"runtime", "entrypoint", "tools", "context", "success_output", "failure_output", "handoff"} <= set(entry)
        assert {"repository_id", "target_commit"} <= set(entry["context"]["required"])
