import json
from code_context_storage_mcp.store import Store

def test_graph_and_index(tmp_path):
    s=Store(str(tmp_path/"db.sqlite"))
    s.upsert("node",{"node_id":"a","repository_id":"r","kind":"Behavior","name":"A","qualified_name":"A","file_path":"A.java","start_line":1,"end_line":2,"language":"java","payload_json":{},"evidence_refs_json":[],"target_commit":"c"})
    s.upsert("node",{"node_id":"b","repository_id":"r","kind":"Data","name":"B","qualified_name":"B","file_path":"B.java","start_line":1,"end_line":2,"language":"java","payload_json":{},"evidence_refs_json":[],"target_commit":"c"})
    s.upsert("edge",{"edge_id":"e","repository_id":"r","from_node_id":"a","to_node_id":"b","edge_type":"reads","semantics_json":{},"evidence_level":"ai_inferred","is_heuristic":True,"evidence_refs_json":[],"target_commit":"c"})
    s.upsert("node_semantic",{"semantic_id":"s","node_id":"a","repository_id":"r","summary":"orders","business_terms_json":[{"normalized_term":"orders"}],"semantic_source":"ai_inferred","evidence_refs_json":[],"status":"accepted","target_commit":"c"})
    fts=s.rebuild_fts("r","c")
    assert fts["indexed_terms"]==1 and fts["indexed_semantics"]==1
    result=s.search("r","orders")[0]
    assert result["node_id"]=="a"
    assert result["semantic_id"]=="s"
    assert result["semantic_status"]=="accepted"
    assert result["semantic_source"]=="ai_inferred"
    assert s.traverse(["a"])[0]["edge_id"]=="e"
    s.close()
