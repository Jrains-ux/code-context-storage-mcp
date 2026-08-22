#!/usr/bin/env python3
"""Portable regression tests for executable Code Mining paths."""
from __future__ import annotations
import json, subprocess, sys, tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

def run(*args: str, cwd: Path | None = None) -> str:
    completed = subprocess.run(args, cwd=cwd, text=True, capture_output=True, encoding="utf-8")
    if completed.returncode:
        raise RuntimeError(" ".join(args) + "\n" + completed.stdout + completed.stderr)
    return completed.stdout

def main() -> int:
    with tempfile.TemporaryDirectory(prefix="code-mining-test-") as temporary:
        repo = Path(temporary) / "repo"; repo.mkdir(); source = repo / "src" / "Demo.java"; source.parent.mkdir()
        source.write_text("package demo; public class Demo { private String id; public String getId() { return id; } }\n", encoding="utf-8")
        run("git", "init", cwd=repo); run("git", "config", "user.email", "test@example.invalid", cwd=repo); run("git", "config", "user.name", "Test", cwd=repo); run("git", "add", ".", cwd=repo); run("git", "commit", "-m", "fixture", cwd=repo); commit=run("git", "rev-parse", "HEAD", cwd=repo).strip()
        manifest={"module_id":"demo","repository_id":"repo:demo","repository_path":str(repo),"target_commit":commit,"status":"pending","files":[{"path":"src/Demo.java","language":"java","status":"pending"}]}
        rules={"schema_version":"2.0","target_commit":commit,"analysis_mode":"ai_file_analysis","rules":[{"rule_id":"java.method","status":"confirmed","enabled":True,"language":"java","kind":"Behavior","candidate_object":"method","sub_kind":"method","create_when":["implemented Java method"],"required_facts":{"declaring_type":"source","parameter_types":"source","return_type":"source"},"optional_facts":["annotations"],"do_not_create_when":["no implementation"],"uncertainty_policy":"unresolved","evidence":[{"path":"src/Demo.java","location":"1","reason":"fixture"}]}]}
        base=Path(temporary); module=base/"manifest.json"; rules_path=base/"node-rules.json"; output=base/"result.json"; module.write_text(json.dumps(manifest),encoding="utf-8"); rules_path.write_text(json.dumps(rules),encoding="utf-8")
        run(sys.executable, str(ROOT.parent / "code-graph-bootstrap" / "scripts" / "validate_node_rules.py"), "--rules-file", str(rules_path))
        node={"node_id":"node:repo:demo:Behavior:method:demo.Demo#getId()","repository_id":"repo:demo","kind":"Behavior","sub_kind":"method","name":"getId","qualified_name":"demo.Demo#getId","signature":"demo.Demo#getId()","file_path":"src/Demo.java","start_line":1,"end_line":1,"language":"java","payload":{"declaring_type":"demo.Demo","parameter_types":[],"return_type":"String"},"evidence_refs":["evidence:demo"],"status":"active","stale":False,"stale_reason":None}; result={"module_id":"demo","target_commit":commit,"nodes":[node],"evidence":[{"evidence_id":"evidence:demo","file_path":"src/Demo.java","start_line":1,"end_line":1,"target_commit":commit}],"coverage":[],"failures":[]}; output.write_text(json.dumps(result),encoding="utf-8")
        ledger=base/"node-analysis.json"; ledger.write_text(json.dumps({"file_path":"src/Demo.java","target_commit":commit,"analysis_status":"completed","full_file_read_confirmed":True,"nodes":[node],"evidence":result["evidence"],"decisions":[{"source_object":"getId","source_range":{"start_line":1,"end_line":1},"decision":"node_created","node_id":node["node_id"],"reason":"implemented method"}],"unresolved_items":[]}),encoding="utf-8")
        run(sys.executable, str(ROOT / "scripts" / "validate_node_analysis.py"), "--analysis", str(ledger))
        run(sys.executable, str(ROOT / "scripts" / "validate_extraction_result.py"), "--result", str(output))
        result=json.loads(output.read_text()); assert len(result["nodes"]) == 1 and result["nodes"][0]["kind"] == "Behavior"
        node=result["nodes"][0]; evidence=result["evidence"][0]["evidence_id"]
        plan=base/"plan.json"; run(sys.executable, str(ROOT / "scripts" / "create_edge_analysis_plan.py"), "--extraction-result", str(output), "--task-id", "demo-0001", "--output", str(plan))
        ai=base/"ai.json"; ai.write_text(json.dumps({"analysis_units":[{"source_node_id":node["node_id"],"status":"analyzed_no_edge","unresolved_reason":None}],"edges":[],"node_semantics":[{"semantic_id":"semantic:"+node["node_id"],"node_id":node["node_id"],"summary":"Returns the identifier.","business_terms":[{"term":"identifier","normalized_term":"identifier","match_type":"inferred","evidence_refs":[evidence]}],"semantic_source":"ai_inferred","evidence_refs":[evidence],"status":"candidate","stale_reason":None}]}),encoding="utf-8")
        edges=base/"edges.json"; semantics=base/"semantics.json"; run(sys.executable, str(ROOT / "scripts" / "apply_ai_analysis_result.py"), "--edge-plan", str(plan), "--ai-result", str(ai), "--edges-output", str(edges), "--semantics-output", str(semantics))
        run(sys.executable, str(ROOT / "scripts" / "validate_artifacts.py"), "--edge-plan", str(plan), "--edges", str(edges), "--semantics", str(semantics), "--node-result", str(output))
    print("Code Mining integration tests passed."); return 0

if __name__ == "__main__": raise SystemExit(main())
