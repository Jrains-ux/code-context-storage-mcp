"""Exercise the executable Business Mining MCP adapter against the real server."""
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
ADAPTER = ROOT / "docs" / "skills" / "business-mining" / "scripts" / "run_mcp_tool.py"


def payload():
    context = {"repository_id": "r", "target_commit": "c"}
    evidence = {"evidence_id": "ev", "repository_id": "r", "evidence_type": "source_range", "file_path": "A.java", "start_line": 1, "end_line": 2, "source_revision": "c", "extractor": "test"}
    node = {"node_id": "n", "repository_id": "r", "kind": "Behavior", "sub_kind": "method", "name": "run", "qualified_name": "A#run", "signature": "void run()", "file_path": "A.java", "start_line": 1, "end_line": 2, "language": "java", "payload": {"declaring_type": "A", "parameter_types": [], "return_type": "void"}, "evidence_refs": ["ev"], "target_commit": "c"}
    edge = {"edge_id": "e", "repository_id": "r", "from_node_id": "n", "to_node_id": "n", "edge_type": "calls", "call_sites": [{"file_path": "A.java", "start_line": 1, "end_line": 1}], "semantics": {"summary": "calls", "interaction_role": "call", "impact": "continues"}, "evidence_level": "ai_inferred", "is_heuristic": True, "evidence_refs": ["ev"], "status": "active", "stale": False, "target_commit": "c"}
    common = {"repository_id": "r", "target_commit": "c", "status": "candidate", "source": "ai_inferred", "evidence_refs": ["ev"]}
    directory = {"scopes": [{**common, "scope_id": "s", "name": "S", "summary": "S"}], "domains": [{**common, "domain_id": "d", "scope_id": "s", "name": "D", "summary": "D"}], "concepts": [{**common, "concept_id": "p", "domain_id": "d", "name": "P", "normalized_name": "p", "summary": "P"}]}
    contexts = [{**common, "context_id": "x", "concept_id": "p", "name": "X", "summary": "X", "trigger_node_ids": ["n"]}]
    mapping = {**common, "mapping_id": "m", "biz_id": "b", "scope_id": "s", "domain_id": "d", "concept_id": "p", "context_id": "x", "document_type": "flow", "title": "T", "requirement": "R", "summary": "M", "preconditions": [], "trigger": {}, "steps": [{"step_id": "step", "order": 1, "step_type": "action", "summary": "Run", "node_ids": ["n"], "edge_ids": ["e"], "depends_on": [], "evidence_refs": ["ev"], "source_read_refs": ["investigation-1"]}], "state_changes": [], "data_changes": [], "side_effects": [], "nodes": [{"node_id": "n", "step_ids": ["step"]}], "edges": [{"edge_id": "e", "step_ids": ["step"]}], "confidence": 0.8, "confirmed_by": None, "created_at": "2026-08-22T00:00:00Z", "updated_at": "2026-08-22T00:00:00Z", "stale_reason": None}
    coverage = {"coverage_id": "coverage-1", "run_id": "run-1", "repository_id": "r", "target_commit": "c", "report": {}, "status": "completed", "recorded_at": "2026-08-22T00:00:00Z"}
    return context, evidence, node, edge, directory, contexts, mapping, coverage


def test_business_mining_adapter_completes_the_nine_tool_flow(tmp_path):
    database = tmp_path / "business-mining.db"
    environment = {
        **os.environ,
        "PYTHONPATH": str(ROOT / "src"),
        "BUSINESS_MINING_MCP_COMMAND": json.dumps(
            [sys.executable, "-m", "code_context_storage_mcp.server", "--database", str(database)]
        ),
    }
    context, evidence, node, edge, directory, contexts, mapping, coverage = payload()

    # Code Mining facts are an immutable input to this Business Mining test.
    server = subprocess.Popen(
        [sys.executable, "-m", "code_context_storage_mcp.server", "--database", str(database)],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        text=True,
        env=environment,
    )
    try:
        server.stdin.write(json.dumps({"jsonrpc": "2.0", "id": "init", "method": "initialize", "params": {"protocolVersion": "2025-03-26", "capabilities": {}, "clientInfo": {"name": "test", "version": "1"}}}) + "\n")
        server.stdin.flush()
        json.loads(server.stdout.readline())
        server.stdin.write(json.dumps({"jsonrpc": "2.0", "method": "notifications/initialized", "params": {}}) + "\n")
        server.stdin.flush()
        for request_id, (name, arguments) in enumerate(
            (
                ("code_facts_commit", {"context": context, "nodes": [node], "evidence": [evidence]}),
                ("edge_batch_upsert", {"context": context, "edges": [edge]}),
            ),
            start=1,
        ):
            server.stdin.write(json.dumps({"jsonrpc": "2.0", "id": request_id, "method": "tools/call", "params": {"name": name, "arguments": arguments}}) + "\n")
            server.stdin.flush()
            response = json.loads(server.stdout.readline())
            assert "error" not in response, response
    finally:
        server.stdin.close()
        server.terminate()
        server.wait(timeout=5)

    sequence = 0

    def call(name, arguments):
        nonlocal sequence
        sequence += 1
        request = tmp_path / f"{sequence:02d}-{name}.request.json"
        output = tmp_path / f"{sequence:02d}-{name}.result.json"
        request.write_text(json.dumps({"jsonrpc": "2.0", "id": sequence, "method": "tools/call", "params": {"name": name, "arguments": arguments}}), encoding="utf-8")
        completed = subprocess.run(
            [sys.executable, str(ADAPTER), "--request", str(request), "--output", str(output)],
            env=environment,
            text=True,
            capture_output=True,
            encoding="utf-8",
        )
        assert completed.returncode == 0, completed.stderr
        return json.loads(output.read_text(encoding="utf-8"))["content"][0]["text"]

    assert json.loads(call("graph_context_get", {**context, "start_node_ids": [node["node_id"]], "direction": "out", "depth": 1, "include": ["node_semantics", "evidence"]}))["nodes"]
    assert len(json.loads(call("node_batch_get", {**context, "node_ids": [node["node_id"]]}))["nodes"]) == 1
    assert len(json.loads(call("evidence_batch_get", {**context, "evidence_ids": [evidence["evidence_id"]]}))["evidence"]) == 1
    assert json.loads(call("business_candidates_validate", {"context": context, "candidates": [directory["scopes"][0]]}))["valid"]
    assert json.loads(call("business_directory_batch_upsert", {"context": context, **directory, "idempotency_key": "directory"}))["committed"]
    assert json.loads(call("business_contexts_batch_upsert", {"context": context, "contexts": contexts, "idempotency_key": "contexts"}))["committed"]
    assert json.loads(call("business_mappings_validate", {"context": context, "mappings": [mapping]}))["valid"]
    assert json.loads(call("business_mappings_batch_upsert", {"context": context, "mappings": [mapping], "idempotency_key": "mapping"}))["committed"]
    assert json.loads(call("business_coverage_record", {"context": context, "coverage": coverage, "idempotency_key": "coverage"}))["status"] == "recorded"


def test_business_mining_adapter_rejects_missing_contract_parameter(tmp_path):
    request = tmp_path / "invalid.request.json"
    request.write_text(
        json.dumps(
            {
                "jsonrpc": "2.0",
                "id": 1,
                "method": "tools/call",
                "params": {
                    "name": "business_directory_batch_upsert",
                    "arguments": {
                        "context": {"repository_id": "r", "target_commit": "c"},
                        "scopes": [],
                        "domains": [],
                    },
                },
            }
        ),
        encoding="utf-8",
    )
    environment = {
        **os.environ,
        "PYTHONPATH": str(ROOT / "src"),
        "BUSINESS_MINING_MCP_COMMAND": json.dumps(
            [sys.executable, "-m", "code_context_storage_mcp.server", "--database", str(tmp_path / "business.db")]
        ),
    }
    completed = subprocess.run(
        [sys.executable, str(ADAPTER), "--request", str(request)],
        env=environment,
        text=True,
        capture_output=True,
        encoding="utf-8",
    )
    assert completed.returncode == 2
    assert "missing required parameters: concepts" in completed.stderr
