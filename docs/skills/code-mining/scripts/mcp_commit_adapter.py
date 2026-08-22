#!/usr/bin/env python3
"""Validate a staged Code Mining batch and invoke a configured MCP JSON-RPC bridge."""
import argparse,json,os,subprocess,sys
from pathlib import Path
def main():
 p=argparse.ArgumentParser();p.add_argument('--method',required=True,choices=['code_facts_validate','code_facts_commit','edge_validate','edge_batch_upsert','node_semantic_validate','node_semantic_batch_upsert','graph_context_get','node_batch_get','evidence_batch_get','semantic_fts_rebuild']);p.add_argument('--params',required=True,type=Path);a=p.parse_args()
 command=os.environ.get('CODE_GRAPH_MCP_COMMAND')
 if not command: print('ERROR: CODE_GRAPH_MCP_COMMAND is required',file=sys.stderr);return 2
 params=json.loads(a.params.read_text(encoding='utf-8-sig'));request={'jsonrpc':'2.0','id':'code-mining','method':'tools/call','params':{'name':a.method,'arguments':params}}
 try: command_parts=json.loads(command)
 except json.JSONDecodeError:
  print('ERROR: CODE_GRAPH_MCP_COMMAND must be a JSON command array, for example ["python","bridge.py"]',file=sys.stderr);return 2
 if not isinstance(command_parts,list) or not command_parts or not all(isinstance(item,str) and item for item in command_parts):
  print('ERROR: CODE_GRAPH_MCP_COMMAND must be a non-empty JSON command array',file=sys.stderr);return 2
 result=subprocess.run(command_parts,input=json.dumps(request)+'\n',text=True,capture_output=True,encoding='utf-8')
 if result.returncode: print(result.stderr,file=sys.stderr);return result.returncode
 try: response=json.loads(result.stdout)
 except json.JSONDecodeError: print('ERROR: MCP bridge returned invalid JSON',file=sys.stderr);return 1
 if response.get('jsonrpc')!='2.0' or response.get('id')!='code-mining' or response.get('error') or 'result' not in response:
  print(json.dumps(response.get('error') or {'message':'invalid MCP JSON-RPC response'}),file=sys.stderr);return 1
 print(json.dumps(response.get('result',{})));return 0
if __name__=='__main__':raise SystemExit(main())
