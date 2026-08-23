#!/usr/bin/env python3
"""Execute one canonical MCP request through CODE_GRAPH_MCP_COMMAND."""
import argparse,json,os,subprocess,sys
from pathlib import Path
def main():
 p=argparse.ArgumentParser();p.add_argument('--request',required=True,type=Path);p.add_argument('--output',type=Path);a=p.parse_args()
 command=os.environ.get('CODE_GRAPH_MCP_COMMAND')
 if not command: print('ERROR: CODE_GRAPH_MCP_COMMAND is required',file=sys.stderr); return 2
 try: parts=json.loads(command)
 except json.JSONDecodeError: print('ERROR: CODE_GRAPH_MCP_COMMAND must be a JSON command array',file=sys.stderr); return 2
 if not isinstance(parts,list) or not parts or not all(isinstance(x,str) and x for x in parts): print('ERROR: invalid MCP command array',file=sys.stderr); return 2
 request=json.loads(a.request.read_text(encoding='utf-8-sig'))
 if request.get('method')!='tools/call' or request.get('params',{}).get('name') not in {
  'code_facts_validate','code_facts_commit','edge_validate','edge_batch_upsert','node_semantic_validate','node_semantic_batch_upsert','graph_context_get','node_batch_get','evidence_batch_get','semantic_fts_rebuild'}:
  print('ERROR: request is not a supported tools/call request',file=sys.stderr); return 2
 handshake={'jsonrpc':'2.0','id':'initialize','method':'initialize','params':{'protocolVersion':'2025-03-26','capabilities':{},'clientInfo':{'name':'code-mining','version':'1'}}}; initialized={'jsonrpc':'2.0','method':'notifications/initialized','params':{}}
 process=subprocess.Popen(parts,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True,encoding='utf-8',errors='replace')
 try:
  process.stdin.write(json.dumps(handshake)+'\n'); process.stdin.flush(); json.loads(process.stdout.readline())
  process.stdin.write(json.dumps(initialized)+'\n'+json.dumps(request)+'\n'); process.stdin.flush(); response=json.loads(process.stdout.readline())
 except json.JSONDecodeError: print('ERROR: MCP bridge returned invalid JSON',file=sys.stderr); return 1
 finally:
  process.stdin.close(); process.terminate(); process.wait(timeout=5)
 if response.get('error') or response.get('jsonrpc')!='2.0' or 'result' not in response: print(json.dumps(response.get('error') or {'message':'invalid MCP response'}),file=sys.stderr); return 1
 result=response['result'];
 if a.output: a.output.write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
 else: print(json.dumps(result,ensure_ascii=False))
 return 0
if __name__=='__main__': raise SystemExit(main())
