import argparse, json, sys
from .store import Store

TOOLS = {
 "put_node":"Persist a validated code fact node.", "put_edge":"Persist a validated code relation.",
 "put_evidence":"Persist immutable evidence metadata.", "put_node_semantic":"Persist candidate or accepted node semantics.",
 "rebuild_semantic_index":"Rebuild derived semantic_fts for a commit.", "get_nodes":"Read nodes by repository, file, or IDs.",
 "get_edges":"Read edges by node IDs or repository.", "search_nodes":"Search accepted semantic terms.",
 "traverse_graph":"Deterministically traverse the code graph.", "record_analysis_run":"Create or update analysis run state.",
 "get_analysis_run":"Read an analysis run.", "health":"Check schema and storage readiness."
}
REQUIRED={"put_node": ["node"], "put_edge":["edge"], "put_evidence":["evidence"], "put_node_semantic":["semantic"], "rebuild_semantic_index":["repository_id","target_commit"], "get_nodes":["repository_id"], "get_edges":["repository_id"], "search_nodes":["repository_id","term"], "traverse_graph":["node_ids"], "record_analysis_run":["run"], "get_analysis_run":["run_id"], "health":[]}

def call(store, name, a):
    missing=[k for k in REQUIRED[name] if k not in a]
    if missing: raise ValueError("missing required arguments: "+", ".join(missing))
    if name.startswith("put_"):
        table={"put_node":"node","put_edge":"edge","put_evidence":"evidence","put_node_semantic":"node_semantic"}[name]
        return {"ok":True,"table":table,"id":store.upsert(table,a[table if table != "node_semantic" else "semantic"])}
    if name=="get_nodes": return {"ok":True,"nodes":store.get_nodes(a["repository_id"],a.get("node_ids"),a.get("file_path"),a.get("target_commit"))}
    if name=="get_edges":
        q="SELECT * FROM edge WHERE repository_id=?"; args=[a["repository_id"]]
        if a.get("node_ids"): q+=" AND (from_node_id IN (%s) OR to_node_id IN (%s))" % (",".join("?"*len(a["node_ids"])),",".join("?"*len(a["node_ids"]))); args += a["node_ids"]*2
        return {"ok":True,"edges":[dict(r) for r in store.db.execute(q,args)]}
    if name=="search_nodes": return {"ok":True,"matches":store.search(a["repository_id"],a["term"],a.get("limit",20))}
    if name=="traverse_graph": return {"ok":True,"edges":store.traverse(a["node_ids"],a.get("depth",1),a.get("direction","out"),a.get("limit",100))}
    if name=="rebuild_semantic_index": return {"ok":True,"terms":store.rebuild_fts(a["repository_id"],a["target_commit"])}
    if name=="record_analysis_run":
        r=a["run"]; store.db.execute("INSERT INTO analysis_runs(run_id,repository_id,target_commit,status,coverage_json,failure_reason,completed_at) VALUES(?,?,?,?,?,?,?) ON CONFLICT(run_id) DO UPDATE SET status=excluded.status,coverage_json=excluded.coverage_json,failure_reason=excluded.failure_reason,completed_at=excluded.completed_at",(r["run_id"],r["repository_id"],r["target_commit"],r["status"],json.dumps(r.get("coverage",{})),r.get("failure_reason"),r.get("completed_at"))); store.db.commit(); return {"ok":True,"run_id":r["run_id"]}
    if name=="get_analysis_run":
        row=store.db.execute("SELECT * FROM analysis_runs WHERE run_id=?",(a["run_id"],)).fetchone(); return {"ok":bool(row),"run":dict(row) if row else None}
    return {"ok":True,"status":"ready"}

def main(argv=None):
    p=argparse.ArgumentParser(); p.add_argument("--database",default=".data/context.db"); args=p.parse_args(argv); store=Store(args.database)
    try:
        for line in sys.stdin:
            try:
                req=json.loads(line); method=req.get("method"); rid=req.get("id")
                if method=="initialize": result={"protocolVersion":"2025-03-26","capabilities":{"tools":{}},"serverInfo":{"name":"code-context-storage-mcp","version":"0.1.0"}}
                elif method=="tools/list": result={"tools":[{"name":n,"description":d,"inputSchema":{"type":"object"}} for n,d in TOOLS.items()]}
                elif method=="tools/call":
                    n=req.get("params",{}).get("name"); result=call(store,n,req.get("params",{}).get("arguments",{})); result={"content":[{"type":"text","text":json.dumps(result,ensure_ascii=False)}],"isError":not result.get("ok",False)}
                else: raise ValueError("method not found")
                print(json.dumps({"jsonrpc":"2.0","id":rid,"result":result},ensure_ascii=False),flush=True)
            except Exception as e: print(json.dumps({"jsonrpc":"2.0","id":locals().get("rid"),"error":{"code":-32602,"message":str(e)}},ensure_ascii=False),flush=True)
    finally: store.close()
if __name__=="__main__": main()
