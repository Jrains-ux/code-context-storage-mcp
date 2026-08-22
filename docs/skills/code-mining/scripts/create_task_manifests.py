#!/usr/bin/env python3
"""Materialize an AI-approved, Manifest-only task plan as serial task manifests."""
from __future__ import annotations
import argparse, json
from collections import defaultdict
from pathlib import Path

def main() -> int:
    p=argparse.ArgumentParser(); p.add_argument('--module-manifest',required=True,type=Path); p.add_argument('--config',required=True,type=Path); p.add_argument('--task-plan',required=True,type=Path); args=p.parse_args()
    module=json.loads(args.module_manifest.read_text(encoding='utf-8')); config=json.loads(args.config.read_text(encoding='utf-8'))
    plan=json.loads(args.task_plan.read_text(encoding='utf-8'))
    scheduler=config.get('scheduler',{})
    if scheduler.get('max_active_agents') != 1: raise SystemExit('max_active_agents must be 1')
    if plan.get('module_id') != module.get('module_id') or not isinstance(plan.get('tasks'),list) or not plan['tasks']: raise SystemExit('task plan must contain tasks for this module')
    eligible={f['path']:f for f in module['files'] if f.get('status') == 'pending' or (f.get('status') == 'failed' and f.get('attempt_count',0) < 5)}
    planned=[]
    for task in plan['tasks']:
        paths=task.get('file_paths')
        if not isinstance(task.get('task_id'),str) or not task['task_id'] or not isinstance(paths,list) or not paths: raise SystemExit('every task plan entry needs task_id and file_paths')
        if len(paths)>scheduler.get('max_files_per_task',30): raise SystemExit('task exceeds configured max_files_per_task')
        if any(path not in eligible for path in paths) or len(paths)!=len(set(paths)): raise SystemExit('task plan contains an ineligible or duplicate file')
        planned.extend(paths)
    if set(planned)!=set(eligible) or len(planned)!=len(set(planned)): raise SystemExit('task plan must cover each eligible module file exactly once')
    root=args.module_manifest.parent/'tasks'; root.mkdir(exist_ok=True); index=0
    for requested in plan['tasks']:
        index+=1; task_id=requested['task_id']; task_files=[]
        for path in requested['file_paths']:
            file=eligible[path]
            task_files.append({'path':file['path'],'language':file['language'],'status':'pending','attempt_count':file.get('attempt_count',0),'max_attempts':5,'code_status':file.get('code_status','pending'),'edge_status':file.get('edge_status','pending'),'semantic_status':file.get('semantic_status','pending'),'failure_reason':None})
        (root/f'{task_id}.json').write_text(json.dumps({'task_id':task_id,'module_id':module['module_id'],'status':'pending','files':task_files},indent=2)+'\n',encoding='utf-8')
    print(f'Created {index} task manifests in {root}')
    return 0
if __name__=='__main__': raise SystemExit(main())
