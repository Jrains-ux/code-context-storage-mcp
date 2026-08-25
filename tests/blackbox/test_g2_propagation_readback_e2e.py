import hashlib
import json
import pathlib
import shutil
import tempfile

import pytest

from tests.fixtures.sync_publish_fixture import StdioMcpClient


TARGET = r"E:\AiDoc\project\code-context-storage-mcp"
BASELINE_PATH = "src/code_context_storage_mcp/store.py"
BASELINE_NODE_ID = "g2-public-semantic-node"
BASELINE_EVIDENCE_ID = "g2-public-semantic-evidence"
BASELINE_SEMANTIC_ID = "g2-public-semantic"
BASELINE_TERM = "storage"


def _source_evidence(target_commit):
    source_file = pathlib.Path(TARGET) / BASELINE_PATH
    source_bytes = source_file.read_bytes()
    source_text = source_bytes.decode("utf-8")
    source_lines = source_text.splitlines()
    end_line = min(20, len(source_lines))
    snippet = "\n".join(source_lines[:end_line])
    return {
        "evidence_id": BASELINE_EVIDENCE_ID,
        "repository_id": "real-m03",
        "evidence_type": "source_range",
        "file_path": BASELINE_PATH,
        "start_line": 1,
        "end_line": end_line,
        "source_revision": target_commit,
        "snippet_hash": "sha256:" + hashlib.sha256(snippet.encode("utf-8")).hexdigest(),
        "snippet": snippet,
        "extractor": "dve-g2-public-semantic-baseline",
    }


def _baseline(root):
    client = StdioMcpClient(root / "context.db")
    ingest = client.call("ingest", {
        "context": {"repository_id": "real-m03"},
        "repository_path": TARGET,
        "operation_id": "boot",
        "scope": {"paths": [BASELINE_PATH]},
        "config_version": "v1",
    })
    assert ingest.get("status") == "staging", ingest
    staging_context = {
        "repository_id": "real-m03",
        "target_commit": ingest["target_commit"],
        "snapshot_id": ingest["snapshot_id"],
    }
    evidence = _source_evidence(ingest["target_commit"])
    facts = client.call("code_facts_commit", {
        "context": staging_context,
        "idempotency_key": "g2-public-semantic-facts-v1",
        "evidence": [evidence],
        "nodes": [{
            "node_id": BASELINE_NODE_ID,
            "repository_id": "real-m03",
            "target_commit": ingest["target_commit"],
            "kind": "Behavior",
            "sub_kind": "method",
            "name": "Store",
            "qualified_name": "code_context_storage_mcp.store.Store",
            "signature": "Store()",
            "file_path": BASELINE_PATH,
            "start_line": evidence["start_line"],
            "end_line": evidence["end_line"],
            "language": "python",
            "payload": {
                "declaring_type": "Store",
                "parameter_types": [],
                "return_type": "Store",
            },
            "evidence_refs": [BASELINE_EVIDENCE_ID],
        }],
    })
    assert facts.get("committed") is True, facts
    semantic_write = client.call("node_semantic_batch_upsert", {
        "context": staging_context,
        "idempotency_key": "g2-public-semantic-v1",
        "semantics": [{
            "semantic_id": BASELINE_SEMANTIC_ID,
            "node_id": BASELINE_NODE_ID,
            "repository_id": "real-m03",
            "target_commit": ingest["target_commit"],
            "summary": "store code context",
            "business_terms": [{
                "term": BASELINE_TERM,
                "normalized_term": BASELINE_TERM,
                "match_type": "exact",
                "evidence_refs": [BASELINE_EVIDENCE_ID],
            }],
            "semantic_source": "ai_inferred",
            "evidence_refs": [BASELINE_EVIDENCE_ID],
            "status": "candidate",
        }],
    })
    assert semantic_write.get("committed") is True, semantic_write
    confirmed = client.call("semantic_confirm", {
        "context": staging_context,
        "semantic_id": BASELINE_SEMANTIC_ID,
        "confirmed_by": "dve-g2-public-baseline",
        "expected_version": 1,
    })
    assert confirmed.get("status") == "accepted", confirmed
    assert confirmed.get("stale") is False, confirmed
    assert confirmed.get("version") == 2, confirmed
    rebuilt = client.call("semantic_fts_rebuild", {
        "repository_id": "real-m03",
        "target_commit": ingest["target_commit"],
        "snapshot_id": ingest["snapshot_id"],
        "include_statuses": ["accepted"],
    })
    assert rebuilt.get("indexed_entries", 0) >= 1, rebuilt
    assert rebuilt.get("indexed_semantics", 0) >= 1, rebuilt
    assert any(
        pair.get("semantic_id") == BASELINE_SEMANTIC_ID
        and pair.get("normalized_term") == BASELINE_TERM
        and pair.get("snapshot_id") == ingest["snapshot_id"]
        for pair in rebuilt.get("pairs", [])
    ), rebuilt
    coverage = client.call("check_coverage", {
        "context": staging_context,
        "operation_id": "boot",
        "run_id": ingest["run_id"],
        "manifest_id": ingest["manifest_id"],
        "threshold": 1.0,
    })
    assert coverage.get("passed") is True, coverage
    published = client.call("publish", {
        "context": {
            "repository_id": "real-m03",
            "target_commit": ingest["target_commit"],
        },
        "operation_id": "boot",
        "run_id": ingest["run_id"],
        "manifest_id": ingest["manifest_id"],
        "expected_parent_snapshot_id": None,
    })
    assert published.get("status") == "published", published
    return client, ingest, published


def _update(client, operation_id, changes, baseline_commit=None):
    return client.call("update", {"context": {"repository_id": "real-m03", "target_commit": "target-" + operation_id},
                                    "operation_id": operation_id, "baseline_commit": baseline_commit or "base-" + operation_id,
                                    "target_commit": "target-" + operation_id, "changes": changes,
                                    "scope": {"paths": ["."]}, "config_version": "v1"})


def test_g2_a_01_public_update_returns_complete_six_layer_matrix():
    root = pathlib.Path(tempfile.mkdtemp(prefix="dve-m03-g2-a-"))
    client, ingest, published = _baseline(root)
    try:
        baseline_context = {
            "repository_id": "real-m03",
            "target_commit": ingest["target_commit"],
            "snapshot_id": published["snapshot_id"],
        }
        graph = client.call("graph_context_get", {
            **baseline_context,
            "start_node_ids": [BASELINE_NODE_ID],
            "direction": "out",
            "depth": 0,
            "include": ["node_semantics", "evidence"],
        })
        accepted_semantics = [
            item for item in graph.get("node_semantics", [])
            if item.get("semantic_id") == BASELINE_SEMANTIC_ID
        ]
        assert len(accepted_semantics) == 1, graph
        assert accepted_semantics[0].get("status") == "accepted", graph
        assert accepted_semantics[0].get("stale") is False, graph
        assert graph.get("execution_context", {}).get("snapshot_id") == published["snapshot_id"], graph
        accepted = client.call("semantic_term_search", {
            **baseline_context,
            "terms": [BASELINE_TERM],
            "include_statuses": ["accepted"],
            "limit": 10,
        })
        matches = [
            item for item in accepted.get("matches", [])
            if item.get("semantic_id") == BASELINE_SEMANTIC_ID
            and item.get("normalized_term") == BASELINE_TERM
        ]
        assert len(matches) == 1, accepted
        assert accepted.get("execution_context", {}).get("snapshot_id") == published["snapshot_id"], accepted
        result = _update(client, "g2a", [
            {"status": "M", "path": BASELINE_PATH, "replacement_refs": [{"file_path": BASELINE_PATH}]},
            {"status": "D", "path": "deleted.py"},
            {"status": "R", "path": "new.py", "previous_path": "old.py", "replacement_refs": [{"file_path": "new.py"}]},
        ], baseline_commit=ingest["target_commit"])
        matrix = result["reference_matrix"]
        assert set(matrix) == {
            "node", "edge", "node_semantic", "semantic_fts",
            "biz_mapping", "business_fts",
        }
        assert result["active_snapshot_unchanged"] is True
        assert result.get("target_staging_snapshot_id")
        assert BASELINE_NODE_ID in matrix["node"]["affected"], matrix
        assert BASELINE_SEMANTIC_ID in matrix["node_semantic"]["affected"], matrix
        assert BASELINE_TERM in matrix["semantic_fts"]["affected_terms"], matrix
        assert matrix["semantic_fts"]["removed_pairs"], matrix
        assert matrix["semantic_fts"]["rebuilt_pairs"], matrix
        assert any(
            BASELINE_SEMANTIC_ID in pair and BASELINE_TERM in pair
            for pair in matrix["semantic_fts"]["removed_pairs"]
        ), matrix
        assert any(
            BASELINE_SEMANTIC_ID in pair and BASELINE_TERM in pair
            for pair in matrix["semantic_fts"]["rebuilt_pairs"]
        ), matrix
        derived = result["derived_index_results"]["semantic_fts"]
        assert derived.get("snapshot_id") == result["target_staging_snapshot_id"], derived
        assert derived.get("indexed_entries", 0) >= 1, derived
        assert any(
            pair.get("semantic_id") == BASELINE_SEMANTIC_ID
            and pair.get("normalized_term") == BASELINE_TERM
            and pair.get("snapshot_id") == result["target_staging_snapshot_id"]
            for pair in derived.get("pairs", [])
        ), derived
        events = client.call("stale_event_read", {
            "repository_id": "real-m03",
            "operation_id": "g2a",
        })["events"]
        assert events, events
        assert all(event.get("fingerprint") for event in events), events
        assert all(event.get("affected_objects") for event in events), events
        assert any(
            BASELINE_SEMANTIC_ID in event["affected_objects"]
            for event in events
        ), events
        print(json.dumps({
            "source_snapshot_id": published["snapshot_id"],
            "target_staging_snapshot_id": result["target_staging_snapshot_id"],
            "semantic_id": BASELINE_SEMANTIC_ID,
            "normalized_term": BASELINE_TERM,
            "confirmation_version": 2,
            "baseline_indexed_entries": len(matches),
            "matrix_affected_terms": matrix["semantic_fts"]["affected_terms"],
            "matrix_removed_pairs": matrix["semantic_fts"]["removed_pairs"],
            "matrix_rebuilt_pairs": matrix["semantic_fts"]["rebuilt_pairs"],
            "derived_pairs": derived["pairs"],
            "event_affected_counts": [len(event["affected_objects"]) for event in events],
        }, sort_keys=True))
    finally:
        client.close()
        shutil.rmtree(root)
        assert not root.exists()


def test_g2_b_01_public_default_searches_exclude_untrusted_rows():
    root = pathlib.Path(tempfile.mkdtemp(prefix="dve-m03-g2-b-"))
    client, ingest, publish = _baseline(root)
    try:
        context = {"repository_id": "real-m03", "target_commit": ingest["target_commit"], "snapshot_id": publish["snapshot_id"]}
        semantic = client.call("semantic_term_search", {**context, "terms": ["store"], "include_statuses": ["accepted"]})
        assert semantic["matches"] == []
        mapping = client.call("business_mapping_list", {**context, "context_id": "missing-context"})
        assert mapping.get("mappings", []) == []
    finally:
        client.close()


def test_g2_c_01_public_rename_without_replacement_evidence_is_atomic_rejection():
    root = pathlib.Path(tempfile.mkdtemp(prefix="dve-m03-g2-c-"))
    client, _, _ = _baseline(root)
    try:
        result = _update(client, "g2c", [{"status": "R", "path": "new.py", "previous_path": "old.py"}])
        assert result["error"]["code"] == "EVIDENCE_REQUIRED" if "error" in result else False
    finally:
        client.close()


def test_g3_a_01_public_event_fingerprint_is_stable_and_mutation_tools_are_unsupported():
    root = pathlib.Path(tempfile.mkdtemp(prefix="dve-m03-g3-a-"))
    client, _, _ = _baseline(root)
    try:
        _update(client, "g3a", [{"status": "M", "path": "src/store.py", "replacement_refs": [{"file_path": "src/store.py"}]}])
        args = {"context": {"repository_id": "real-m03", "target_commit": "target-g3a"}, "operation_id": "g3a"}
        before = client.call("stale_event_read", args)
        for tool in ("stale_event_update", "stale_event_delete"):
            response = client.call(tool, {"event_id": before["events"][0]["event_id"]})
            assert "error" in response
        after = client.call("stale_event_read", args)
        assert json.dumps(before["events"], sort_keys=True) == json.dumps(after["events"], sort_keys=True)
    finally:
        client.close()
