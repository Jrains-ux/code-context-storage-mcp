"""Public MCP black-box tests for the Skill control-plane runner."""

import json
import subprocess
from pathlib import Path

from tests.fixtures.sync_publish_fixture import StdioMcpClient


REAL_REPOSITORY = Path(r"E:\Download\spring-boot-demo-master\spring-boot-demo-29-1")


def _tools():
    completed = subprocess.run(
        ["fastmcp", "list", "--command", "code-context-storage-mcp", "--json", "--timeout", "10"],
        capture_output=True, text=True, check=True, timeout=30,
    )
    return {item["name"]: item for item in json.loads(completed.stdout)["tools"]}


def _request(skill="bootstrap", operation="runner-001", **payload):
    return {
        "request_id": "req-" + operation,
        "operation_id": operation,
        "skill_name": skill,
        "trigger_text": "初始化索引并构建代码图谱" if skill == "bootstrap" else "执行查询",
        "payload": payload,
        "schema_version": "skill.v1",
        "tool_version": "code-context-mcp/2.0",
    }


def test_runner_is_public_and_schema_is_observable():
    tools = _tools()
    assert {"skill_trigger", "skill_status", "skill_events"} <= tools.keys()
    assert set(tools["skill_trigger"]["inputSchema"]["required"]) >= {
        "request_id", "operation_id", "skill_name", "trigger_text", "payload"
    }


def test_runner_envelope_and_schema_errors(tmp_path):
    with StdioMcpClient(tmp_path / "runner-errors.db") as client:
        missing = client.call("skill_trigger", {"operation_id": "missing-request", "skill_name": "bootstrap", "trigger_text": "x", "payload": {}})
        assert missing["error"]["code"] == "REQUEST_ID_REQUIRED"
        unknown = client.call("skill_trigger", _request("not-a-skill", "runner-unknown"))
        assert unknown["error"]["code"] == "SKILL_NOT_FOUND"
        version = client.call("skill_trigger", {**_request(operation="runner-version"), "schema_version": "skill.v9"})
        assert version["error"]["code"] == "UNSUPPORTED_SCHEMA_VERSION"


def test_runner_bootstrap_real_project_emits_ordered_public_events(tmp_path):
    with StdioMcpClient(tmp_path / "runner-real.db") as client:
        result = client.call("skill_trigger", _request(
            operation="runner-real", repository_id="spring-boot-demo-29-1",
            repository_path=str(REAL_REPOSITORY), scope={"paths": ["."]}, config_version="runner-v1",
        ))
        assert result["status"] == "completed", result
        assert result["job_id"]
        status = client.call("skill_status", {"job_id": result["job_id"]})
        assert status["status"] == "completed"
        events = client.call("skill_events", {"job_id": result["job_id"]})
        kinds = [event["kind"] for event in events["events"]]
        assert kinds[:2] == ["skill.trigger", "skill.parsed"]
        assert "mcp.request" in kinds and "mcp.response" in kinds
        assert kinds.index("skill.trigger") < kinds.index("skill.parsed") < kinds.index("mcp.request")
        parsed = next(event["parsed"] for event in events["events"] if event["kind"] == "skill.parsed")
        assert parsed["repository_id"] == "spring-boot-demo-29-1"
        assert parsed["config_version"] == "runner-v1"
        assert result["execution_context"]["schema_version"] == "skill.v1"
        assert result["result"]["snapshot_id"]
        assert result["result"]["source_revision"].startswith("content:")


def test_runner_replay_and_payload_conflict(tmp_path):
    with StdioMcpClient(tmp_path / "runner-replay.db") as client:
        request = _request("query", "runner-replay", repository_id="repo", snapshot_id="snap", source_revision="content:base", query="订单")
        first = client.call("skill_trigger", request)
        replay = client.call("skill_trigger", request)
        assert replay["idempotent_replay"] is True
        assert replay["job_id"] == first["job_id"]
        conflict = client.call("skill_trigger", {**request, "trigger_text": "不同的请求"})
        assert conflict["error"]["code"] == "OPERATION_PAYLOAD_CONFLICT"


def test_unavailable_skill_is_explicitly_classified(tmp_path):
    with StdioMcpClient(tmp_path / "runner-blocked.db") as client:
        result = client.call("skill_trigger", _request("evaluation", "runner-eval", repository_id="repo"))
        assert result["status"] == "completed"
        assert result["result"]["classification"] == "BLACKBOX_UNPROVABLE_EVALUATION_RUN"


def test_all_seven_skill_names_have_versioned_parsed_events(tmp_path):
    expected = {"bootstrap", "sync", "query", "mining", "knowledge_generate", "evaluation", "admin"}
    with StdioMcpClient(tmp_path / "runner-seven.db") as client:
        for index, skill in enumerate(sorted(expected)):
            payload = {"repository_id": "repo-orders", "config_version": "cfg-v1"}
            if skill == "query":
                payload.update({"snapshot_id": "snap-published-001", "source_revision": "content:target", "query": "订单"})
            result = client.call("skill_trigger", _request(skill, f"runner-seven-{index}", **payload))
            assert result["job_id"]
            events = client.call("skill_events", {"job_id": result["job_id"]})["events"]
            parsed = next(event["parsed"] for event in events if event["kind"] == "skill.parsed")
            assert parsed["skill_name"] == skill
            assert parsed["schema_version"] == "skill.v1"
            assert parsed["tool_version"] == "code-context-mcp/2.0"
            assert parsed["request_hash"].startswith("sha256:")


def test_runner_does_not_cross_route_skill_names(tmp_path):
    with StdioMcpClient(tmp_path / "runner-routing.db") as client:
        result = client.call("skill_trigger", _request("mining", "runner-routing", repository_id="repo-orders"))
        events = client.call("skill_events", {"job_id": result["job_id"]})["events"]
        assert not any(event.get("tool") in {"publish", "update", "query"} for event in events)
        assert result["result"]["classification"] == "BLACKBOX_UNPROVABLE_MINING"
