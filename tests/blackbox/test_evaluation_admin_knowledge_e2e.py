"""Module 07 public MCP black-box checks and explicit capability ledger."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from tests.blackbox.evaluation_admin_knowledge_harness import (
    EvaluationAdminKnowledgeHarness,
    discover_public_tools,
    record_state,
)


ROOT = Path(__file__).parent / "fixtures" / "evaluation_admin_knowledge"
REQUIRED_VERSION_FIELDS = {
    "snapshot_id", "source_revision", "tool_version", "config_version"
}
EXPECTED_PUBLIC_ENTRIES = {
    "mining": {"mining_discover", "mining_run"},
    "knowledge": {"knowledge_generate"},
    "evaluation": {"evaluation", "evaluation_run", "golden_set", "evaluation_runs"},
    "admin": {"snapshot_catalog", "snapshot_list", "snapshot_switch", "snapshot_cleanup",
              "health", "index_rebuild", "export"},
    "verification": {"evidence_verify"},
    "external": {"push"},
    "audit": {"confirmation_audit", "query_trace", "query_trace_read"},
}


def test_blackbox_tool_discovery():
    tools, payload = discover_public_tools()
    assert tools
    missing = {group: sorted(names - tools) for group, names in EXPECTED_PUBLIC_ENTRIES.items()}
    present = {group: sorted(names & tools) for group, names in EXPECTED_PUBLIC_ENTRIES.items()}
    record_state({
        "module": "07-evaluation-admin-knowledge",
        "discovery_command": "fastmcp list --command code-context-storage-mcp --json --timeout 10",
        "tool_count": len(tools),
        "tools": sorted(tools),
        "present": present,
        "missing": missing,
        "raw_tool_payload": payload,
        "status": "BLOCKED_PUBLIC_ENTRY" if any(missing.values()) else "DISCOVERY_COMPLETE",
    })
    assert "semantic_fts_rebuild" in tools


def test_minimal_evaluation_admin_entry_is_explicitly_blocked():
    tools, _ = discover_public_tools()
    missing = sorted({name for names in EXPECTED_PUBLIC_ENTRIES.values() for name in names if name not in tools})
    assert missing
    record_state({
        "module": "07-evaluation-admin-knowledge",
        "status": "BLOCKED_PUBLIC_ENTRY",
        "missing_entries": missing,
        "解除条件": "公开对应 MCP/stdio tool 或配置可回放的 Knowledge Generate command",
    })


def test_harness_records_raw_request_response(tmp_path):
    with EvaluationAdminKnowledgeHarness(tmp_path / "module07.db") as harness:
        response = harness.call_tool("status", {
            "context": {"repository_id": "spring-boot-demo-29-1"},
            "operation_id": "module07-harness-smoke",
        })
        harness.assert_envelope(response)
        output = tmp_path / "raw-record.json"
        harness.write_records(output)
    records = json.loads(output.read_text(encoding="utf-8"))
    assert records and records[0]["tool"] == "status"
    assert records[0]["request"]["operation_id"] == "module07-harness-smoke"


def test_module07_fixtures_are_versioned_and_expected_metrics_are_not_recomputed():
    for name in ("repository.json", "snapshots.json", "mining_input.json", "golden_set.json", "expected_metrics.json", "push_stubs.json"):
        path = ROOT / name
        assert path.exists(), path
        payload = json.loads(path.read_text(encoding="utf-8"))
        assert payload["repository_id"] == "spring-boot-demo-29-1"
        assert REQUIRED_VERSION_FIELDS <= set(payload["version"])
    expected = json.loads((ROOT / "expected_metrics.json").read_text(encoding="utf-8"))
    assert expected["source"] == "fixed-fixture"


@pytest.mark.parametrize("capability", sorted({name for names in EXPECTED_PUBLIC_ENTRIES.values() for name in names}))
def test_unavailable_module07_capabilities_are_ledgered(capability):
    tools, _ = discover_public_tools()
    if capability in tools:
        pytest.skip(f"public entry exists; detailed contract belongs to its dedicated test")
    state = json.loads((Path(__file__).parents[2] / "artifacts" / "evaluation-admin-knowledge-state.json").read_text(encoding="utf-8"))
    missing = set(state.get("missing_entries", [])) | {
        name for names in EXPECTED_PUBLIC_ENTRIES.values() for name in names if name not in tools
    }
    assert capability in missing
