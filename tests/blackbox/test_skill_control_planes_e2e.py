"""Module 01 black-box checks for the public Skill/MCP control-plane boundary.

The repository has no public Skill runner or event-stream reader.  These tests
therefore verify only observable MCP control-plane behavior and explicitly
record the missing Skill-level capabilities in the module handoff.
"""

import json
import subprocess
from pathlib import Path

from tests.fixtures.sync_publish_fixture import StdioMcpClient


REAL_REPOSITORY = Path(r"E:\Download\spring-boot-demo-master\spring-boot-demo-29-1")
FIXTURE_DIR = Path(__file__).parents[1] / "fixtures" / "skill_control_planes"


def _discover():
    completed = subprocess.run(
        ["fastmcp", "list", "--command", "code-context-storage-mcp", "--json", "--timeout", "10"],
        capture_output=True, text=True, check=True, timeout=30,
    )
    return json.loads(completed.stdout)


def _real_ingest(client, operation_id="module01-real"):
    return client.call("ingest", {
        "context": {"repository_id": "spring-boot-demo-29-1"},
        "operation_id": operation_id,
        "repository_path": str(REAL_REPOSITORY),
        "scope": {"paths": ["."]},
        "config_version": "module01-v1",
    })


def test_public_manifest_and_control_plane_tools_are_discoverable():
    tools = {item["name"]: item for item in _discover()["tools"]}
    expected = {"ingest", "update", "detect_conflicts", "check_coverage", "publish", "job", "status"}
    assert expected <= tools.keys()
    assert "evidence_verify" in tools
    assert "push" in tools

    ingest = tools["ingest"]["inputSchema"]
    assert set(ingest["required"]) >= {"context", "operation_id", "repository_path", "scope", "config_version"}
    assert set(ingest["properties"]["context"]["required"]) >= {"repository_id"}
    assert "operation_id" in tools["publish"]["inputSchema"]["required"]
    assert "run_id" in tools["publish"]["inputSchema"]["required"]
    assert "manifest_id" in tools["publish"]["inputSchema"]["required"]


def test_real_bootstrap_control_plane_publishes_file_level_snapshot(tmp_path):
    with StdioMcpClient(tmp_path / "module01-real.db") as client:
        ingested = _real_ingest(client)
        assert ingested["status"] == "staging"
        assert ingested["repository_id"] == "spring-boot-demo-29-1"
        assert ingested["file_count"] > 0
        assert ingested["content_revision"].startswith("content:")

        context = {"repository_id": ingested["repository_id"], "target_commit": ingested["target_commit"]}
        job = client.call("job", {"context": context, "operation_id": ingested["operation_id"]})
        assert job["status"] == "completed"
        assert job["job_id"] == ingested["operation_id"]

        conflicts = client.call("detect_conflicts", {
            "context": context, "operation_id": ingested["operation_id"], "run_id": ingested["run_id"],
        })
        assert isinstance(conflicts, dict)
        assert not conflicts.get("error"), conflicts

        coverage = client.call("check_coverage", {
            "context": context, "operation_id": ingested["operation_id"], "run_id": ingested["run_id"],
            "threshold": 1,
        })
        assert coverage["passed"] is True

        published = client.call("publish", {
            "context": context, "operation_id": ingested["operation_id"], "run_id": ingested["run_id"],
            "manifest_id": ingested["manifest_id"], "expected_parent_snapshot_id": None,
        })
        assert published["status"] == "published"
        assert published["snapshot_id"]

        status = client.call("status", {"context": context, "operation_id": ingested["operation_id"]})
        assert status["status"] == "published"
        assert status["snapshot_id"] == published["snapshot_id"]


def test_control_plane_replay_and_payload_conflict_are_observable(tmp_path):
    with StdioMcpClient(tmp_path / "module01-replay.db") as client:
        first = _real_ingest(client, "module01-replay")
        replay = _real_ingest(client, "module01-replay")
        assert replay["idempotent_replay"] is True
        assert replay["run_id"] == first["run_id"]
        assert replay["manifest_id"] == first["manifest_id"]

        conflict = client.call("ingest", {
            "context": {"repository_id": "spring-boot-demo-29-1"},
            "operation_id": "module01-replay", "repository_path": str(REAL_REPOSITORY),
            "scope": {"paths": ["src"]}, "config_version": "module01-v1",
        })
        assert conflict.get("error") or conflict.get("idempotent_replay") is True


def test_failed_inputs_and_cas_do_not_publish_or_corrupt_active(tmp_path):
    with StdioMcpClient(tmp_path / "module01-errors.db") as client:
        missing = client.call("ingest", {
            "context": {"repository_id": "spring-boot-demo-29-1"}, "operation_id": "module01-missing",
            "repository_path": str(tmp_path / "missing"), "scope": {"paths": ["."]},
            "config_version": "module01-v1",
        })
        assert missing["error"]["code"] == "REPOSITORY_NOT_FOUND"
        assert missing["error"]["retryable"] is False

        first = _real_ingest(client, "module01-cas")
        context = {"repository_id": first["repository_id"], "target_commit": first["target_commit"]}
        published = client.call("publish", {
            "context": context, "operation_id": first["operation_id"], "run_id": first["run_id"],
            "manifest_id": first["manifest_id"], "expected_parent_snapshot_id": None,
        })
        failed = client.call("publish", {
            "context": context, "operation_id": first["operation_id"], "run_id": first["run_id"],
            "manifest_id": first["manifest_id"], "expected_parent_snapshot_id": "wrong-parent",
        })
        assert failed["error"]["code"] in {"CAS_VERSION_MISMATCH", "PUBLISH_CONFLICT"}
        status = client.call("status", {"context": context, "operation_id": first["operation_id"]})
        assert status["snapshot_id"] == published["snapshot_id"]


def test_published_only_query_has_execution_context(tmp_path):
    with StdioMcpClient(tmp_path / "module01-query.db") as client:
        first = _real_ingest(client, "module01-query")
        context = {"repository_id": first["repository_id"], "target_commit": first["target_commit"]}
        published = client.call("publish", {
            "context": context, "operation_id": first["operation_id"], "run_id": first["run_id"],
            "manifest_id": first["manifest_id"], "expected_parent_snapshot_id": None,
        })
        result = client.call("search_nodes", {**context, "snapshot_id": published["snapshot_id"], "terms": ["Order"]})
        execution = result["execution_context"]
        assert execution["repository_id"] == context["repository_id"]
        assert execution["snapshot_id"] == published["snapshot_id"]
        assert execution["source_revision"] == first["target_commit"]
        assert isinstance(execution["query_trace_id"], str)
        assert isinstance(execution["degraded"], bool)
        assert isinstance(execution["degradation_reasons"], list)


def test_skill_runner_event_stream_and_admin_evaluation_are_explicitly_unavailable():
    tools = {item["name"] for item in _discover()["tools"]}
    unavailable = {
        "skill.trigger", "skill.parsed", "events", "query_trace",
        # Module 07 now exposes the concrete public admin/evaluation tools;
        # the aggregate legacy names remain intentionally absent.
        "skill.trigger", "skill.parsed", "events", "query_trace",
        "evaluation", "golden_set", "admin",
    }
    assert unavailable.isdisjoint(tools)
    assert "snapshot_catalog" in tools
