import json
import os
import subprocess
import sys
from pathlib import Path

from tests.test_query_read_tools import _context, _directory, _evidence, _mapping, _node, _semantic


def test_query_tools_against_real_stdio_server(tmp_path):
    commit = "a" * 40
    context = {"repository_id": "orders", "target_commit": commit}
    env = {**os.environ, "PYTHONPATH": str(Path(__file__).parents[1] / "src")}
    process = subprocess.Popen([sys.executable, "-m", "code_context_storage_mcp.server", "--database", str(tmp_path / "query.db")], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, env=env)
    process.stdin.write(json.dumps({"jsonrpc": "2.0", "id": "init", "method": "initialize", "params": {"protocolVersion": "2025-03-26", "capabilities": {}, "clientInfo": {"name": "test", "version": "1"}}}) + "\n")
    process.stdin.flush()
    json.loads(process.stdout.readline())
    process.stdin.write(json.dumps({"jsonrpc": "2.0", "method": "notifications/initialized", "params": {}}) + "\n")
    process.stdin.flush()
    sequence = 0

    def call(name, arguments):
        nonlocal sequence
        sequence += 1
        process.stdin.write(json.dumps({"jsonrpc": "2.0", "id": sequence, "method": "tools/call", "params": {"name": name, "arguments": arguments}}) + "\n")
        process.stdin.flush()
        response = json.loads(process.stdout.readline())
        assert "error" not in response, response
        return json.loads(response["result"]["content"][0]["text"])

    try:
        node_ids = ["timeout-trigger", "close-if-unpaid", "manual-close"]
        evidence = [_evidence(f"ev-{node_id}", commit) for node_id in node_ids] + [_evidence("ev-timeout-handler-a", commit)]
        nodes = [_node(node_id, commit) for node_id in node_ids]
        assert call("code_facts_commit", {"context": context, "nodes": nodes, "evidence": evidence})["committed"]

        semantics = [_semantic("semantic-timeout", "timeout-trigger", ["timeout close"], commit)]
        assert call("node_semantic_batch_upsert", {"context": context, "semantics": semantics})["committed"]
        directory = _directory(commit)
        assert call("business_directory_batch_upsert", {"context": context, **directory})["committed"]
        contexts = [_context("unpaid-order-timeout", ["timeout-trigger", "close-if-unpaid"], commit), _context("user-manual-close", ["manual-close"], commit)]
        assert call("business_contexts_batch_upsert", {"context": context, "contexts": contexts})["committed"]
        timeout_mapping = _mapping("mapping-timeout-close", "unpaid-order-timeout", ["timeout-trigger", "close-if-unpaid"], commit)
        manual_mapping = _mapping("mapping-manual-close", "user-manual-close", ["manual-close", "close-if-unpaid"], commit)
        assert call("business_mappings_batch_upsert", {"context": context, "mappings": [timeout_mapping, manual_mapping]})["committed"]

        contexts_out = call("business_context_list", {**context, "concept_id": "order.lifecycle.close"})["contexts"]
        assert [item["context_id"] for item in contexts_out] == ["unpaid-order-timeout", "user-manual-close"]
        timeout_out = call("business_mapping_list", {**context, "context_id": "unpaid-order-timeout"})["mappings"][0]
        assert timeout_out["context_id"] == "unpaid-order-timeout"
        assert set(timeout_out["nodes"]) == {"timeout-trigger", "close-if-unpaid"}

        semantic_out = call("semantic_term_search", {**context, "terms": ["timeout close"], "include_statuses": ["candidate"]})
        assert semantic_out["matches"][0]["semantic_status"] == "candidate"
        assert semantic_out["matches"][0]["semantic_source"] == "ai_inferred"
        graph = call("graph_context_get", {**context, "start_node_ids": timeout_out["nodes"], "direction": "out", "depth": 1, "include": ["evidence"]})
        assert {item["node_id"] for item in graph["nodes"]} == {"timeout-trigger", "close-if-unpaid"}
        assert "manual-close" not in {item["node_id"] for item in graph["nodes"]}
        evidence_out = call("evidence_batch_get", {**context, "evidence_ids": ["ev-timeout-trigger"], "include_snippet": False})
        assert evidence_out["evidence"][0]["file_path"] == "orders.py"
        assert evidence_out["evidence"][0]["start_line"] == 1
        assert evidence_out["evidence"][0]["end_line"] == 5
        assert evidence_out["evidence"][0]["source_revision"] == commit
    finally:
        process.stdin.close()
        process.terminate()
        process.wait(timeout=5)
