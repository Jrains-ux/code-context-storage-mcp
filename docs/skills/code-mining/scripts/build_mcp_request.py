#!/usr/bin/env python3
"""Build a canonical MCP tools/call request from a structured arguments file."""
import argparse, json
from pathlib import Path

TOOLS={
 'code_facts_validate':('context',), 'code_facts_commit':('context',),
 'edge_validate':('context','edges'), 'edge_batch_upsert':('context','edges'),
 'node_semantic_validate':('context','semantics'), 'node_semantic_batch_upsert':('context','semantics'),
 'graph_context_get':('repository_id','target_commit','start_node_ids'),
 'node_batch_get':('repository_id','target_commit','node_ids'),
 'evidence_batch_get':('repository_id','target_commit','evidence_ids'),
 'semantic_fts_rebuild':('repository_id','target_commit'),
}
def main():
 p=argparse.ArgumentParser(); p.add_argument('--tool',required=True,choices=sorted(TOOLS)); p.add_argument('--arguments',required=True,type=Path); p.add_argument('--output',required=True,type=Path); p.add_argument('--request-id',default='code-mining'); a=p.parse_args()
 args=json.loads(a.arguments.read_text(encoding='utf-8-sig'))
 if not isinstance(args,dict): raise SystemExit('arguments must be a JSON object')
 missing=[k for k in TOOLS[a.tool] if not args.get(k)]
 if missing: raise SystemExit('missing required arguments: '+', '.join(missing))
 request={'jsonrpc':'2.0','id':a.request_id,'method':'tools/call','params':{'name':a.tool,'arguments':args}}
 a.output.parent.mkdir(parents=True,exist_ok=True); a.output.write_text(json.dumps(request,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
if __name__=='__main__': main()
