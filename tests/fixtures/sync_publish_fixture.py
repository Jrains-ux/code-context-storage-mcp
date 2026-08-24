"""Deterministic control-plane fixture for sync publish tests."""

import hashlib
import json
import os
import subprocess
import sys


def complete_manifest(store, operation_id, manifest_id="manifest-1"):
    operation = store.sync_operation(operation_id)
    repo, commit = operation["repository_id"], operation["target_commit"]
    run = store.analysis_run_for_operation(operation_id)
    if run["status"] != "completed":
        store.update_analysis_run(run["run_id"], "running", "indexing", {})
        store.update_analysis_run(run["run_id"], "completed", "validated", {})
    evidence = {"evidence_id": "ev-1", "repository_id": repo, "evidence_type": "source_range", "file_path": "src/App.java", "start_line": 1, "end_line": 2,
                "source_revision": commit, "extractor": "fixture"}
    node = {"node_id": "node-1", "repository_id": repo, "kind": "Behavior", "sub_kind": "method",
            "name": "run", "qualified_name": "Fixture#run", "file_path": "new.py", "start_line": 1,
            "end_line": 2, "language": "python", "payload_json": json.dumps({"declaring_type": "Fixture", "parameter_types": [], "return_type": "None"}),
            "evidence_refs_json": json.dumps(["ev-1"]), "target_commit": commit}
    with store.db:
        store.db.execute("INSERT OR IGNORE INTO evidence(evidence_id,repository_id,evidence_type,source_revision,extractor) VALUES (?,?,?,?,?)",
                         (evidence["evidence_id"], repo, evidence["evidence_type"], commit, evidence["extractor"]))
        store.db.execute("INSERT OR IGNORE INTO node(node_id,repository_id,kind,sub_kind,name,qualified_name,file_path,start_line,end_line,language,payload_json,evidence_refs_json,target_commit) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
                         (node["node_id"], repo, node["kind"], node["sub_kind"], node["name"], node["qualified_name"], node["file_path"], node["start_line"], node["end_line"], node["language"], node["payload_json"], node["evidence_refs_json"], commit))
        store.db.execute("INSERT OR IGNORE INTO edge(edge_id,repository_id,from_node_id,to_node_id,edge_type,semantics_json,evidence_level,is_heuristic,evidence_refs_json,target_commit) VALUES (?,?,?,?,?,?,?,?,?,?)",
                         ("edge-1", repo, "node-1", "node-1", "calls", json.dumps({"summary":"self", "interaction_role":"call", "impact":"none"}), "ai_inferred", 1, json.dumps(["ev-1"]), commit))
        store.db.execute("INSERT OR IGNORE INTO node_semantic(semantic_id,node_id,repository_id,summary,business_terms_json,semantic_source,evidence_refs_json,status,target_commit) VALUES (?,?,?,?,?,?,?,?,?)",
                         ("semantic-1", "node-1", repo, "fixture", json.dumps([{"term":"run","normalized_term":"run","match_type":"exact","evidence_refs":["ev-1"]}]), "ai_inferred", json.dumps(["ev-1"]), "candidate", commit))
    items = []
    for artifact_type, object_id, file_path in [("file", "new.py", "new.py"), ("node", "node-1", "new.py"), ("edge", "edge-1", "new.py"), ("evidence", "ev-1", "new.py"), ("semantic", "semantic-1", "new.py")]:
        items.append({"artifact_id": f"{artifact_type}-1", "artifact_type": artifact_type, "object_id": object_id,
                      "file_path": file_path, "status": "completed", "source_revision": commit})
    manifest = {"manifest_id": manifest_id, "run_id": f"run-{operation_id}", "repository_id": repo,
                "target_commit": commit, "scope": operation["scope"], "config_version": operation["config_version"],
                "status": "completed", "manifest_hash": hashlib.sha256(manifest_id.encode()).hexdigest(),
                "artifact_counts": {"files": 1, "nodes": 1, "edges": 1, "semantics": 1, "evidence": 1, "mappings": 0},
                "truncation": {"truncated": False}}
    return manifest, items


class StdioMcpClient:
    def __init__(self, database):
        env = {**os.environ, "PYTHONPATH": str(__import__("pathlib").Path(__file__).parents[2] / "src")}
        self.process = subprocess.Popen([sys.executable, "-m", "code_context_storage_mcp.server", "--database", str(database)], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, encoding="utf-8", env=env)
        self.sequence = 0
        self._send({"jsonrpc": "2.0", "id": "initialize", "method": "initialize", "params": {"protocolVersion": "2025-03-26", "capabilities": {}, "clientInfo": {"name": "fixture", "version": "1"}}})
        self._read()
        self._send({"jsonrpc": "2.0", "method": "notifications/initialized", "params": {}})

    def _send(self, request):
        self.process.stdin.write(json.dumps(request) + "\n")
        self.process.stdin.flush()

    def _read(self):
        return json.loads(self.process.stdout.readline())

    def call(self, name, arguments):
        self.sequence += 1
        self._send({"jsonrpc": "2.0", "id": self.sequence, "method": "tools/call", "params": {"name": name, "arguments": arguments}})
        response = self._read()
        if "error" in response:
            return response
        text = response["result"]["content"][0]["text"]
        try:
            return json.loads(text)
        except json.JSONDecodeError:
            return {"error": {"code": "MCP_TOOL_ERROR", "message": text}}

    def close(self):
        if self.process.poll() is None:
            self.process.terminate()
            self.process.wait(timeout=5)

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.close()
