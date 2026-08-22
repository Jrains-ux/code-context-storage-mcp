#!/usr/bin/env python3
"""Atomically apply one file-stage result to task and module manifests."""
import argparse,json,os,tempfile
from datetime import datetime, timezone
from pathlib import Path
def load(p): return json.loads(p.read_text(encoding='utf-8'))
def save(p,v):
 fd, name=tempfile.mkstemp(prefix=p.name+'.', suffix='.tmp', dir=p.parent, text=True)
 try:
  with os.fdopen(fd,'w',encoding='utf-8') as out: out.write(json.dumps(v,indent=2)+'\n')
  os.replace(name,p)
 except Exception:
  if os.path.exists(name): os.unlink(name)
  raise
def apply(files,path,stage,result,reason):
 for f in files:
  if f['path']==path:
   f[stage]=result
   if result=='failed':
    f['attempt_count']=f.get('attempt_count',0)+1
    f['failure_reason']=reason or 'unspecified failure'
    f.setdefault('failure_history',[]).append({'stage':stage,'reason':f['failure_reason'],'at':datetime.now(timezone.utc).isoformat()})
    if f['attempt_count'] >= f.get('max_attempts',5): f['status']='failed'
   statuses=[f.get('code_status'),f.get('edge_status'),f.get('semantic_status')]
   f['status']='completed' if statuses==['completed','completed','candidate_created'] else 'failed' if 'failed' in statuses else 'pending'
   return
 raise ValueError('file not found')
def main():
 p=argparse.ArgumentParser();p.add_argument('--task',required=True,type=Path);p.add_argument('--module',required=True,type=Path);p.add_argument('--global-manifest',type=Path);p.add_argument('--path',required=True);p.add_argument('--stage',required=True,choices=['code_status','edge_status','semantic_status']);p.add_argument('--result',required=True,choices=['pending','completed','candidate_created','failed']);p.add_argument('--reason');a=p.parse_args()
 if a.result=='failed' and not a.reason: raise SystemExit('--reason is required for failed stage results')
 t=load(a.task);m=load(a.module);apply(t['files'],a.path,a.stage,a.result,a.reason);apply(m['files'],a.path,a.stage,a.result,a.reason);t['status']='completed' if all(x['status']=='completed' for x in t['files']) else 'failed' if any(x['status']=='failed' and x.get('attempt_count',0)>=5 for x in t['files']) else 'pending';m['status']='completed' if all(x['status']=='completed' for x in m['files']) else 'failed' if any(x['status']=='failed' and x.get('attempt_count',0)>=5 for x in m['files']) else 'pending';save(a.task,t);save(a.module,m)
 if a.global_manifest:
  g=load(a.global_manifest); module_id=m.get('module_id'); matches=[entry for entry in g.get('modules',[]) if entry.get('module_id')==module_id]
  if len(matches)!=1: raise SystemExit('global manifest must contain exactly one matching module')
  matches[0]['status']=m['status']; save(a.global_manifest,g)
 return 0
if __name__=='__main__':raise SystemExit(main())
