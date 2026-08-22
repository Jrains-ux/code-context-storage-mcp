#!/usr/bin/env python3
"""Materialize one Code Mining-owned module manifest from the Bootstrap global manifest."""
import argparse, hashlib, json, subprocess
from pathlib import Path
def main():
 p=argparse.ArgumentParser(); p.add_argument('--global-manifest',required=True,type=Path); p.add_argument('--module-id',required=True); p.add_argument('--output',required=True,type=Path); a=p.parse_args()
 g=json.loads(a.global_manifest.read_text(encoding='utf-8-sig')); entries=[m for m in g.get('modules',[]) if m.get('module_id')==a.module_id]
 if len(entries)!=1: raise SystemExit('global manifest must contain exactly one requested module')
 entry=entries[0]; repo=g['repository_path']; commit=g['target_commit']; listing=subprocess.run(['git','-C',repo,'ls-tree','-r','--name-only',commit,'--',entry['path']],text=True,capture_output=True,encoding='utf-8')
 if listing.returncode: raise SystemExit(listing.stderr.strip() or 'git ls-tree failed')
 files=[]
 for path in (line.strip() for line in listing.stdout.splitlines()):
  suffix=Path(path).suffix.lower(); language={'.java':'java','.kt':'kotlin','.groovy':'groovy','.py':'python','.js':'javascript','.ts':'typescript','.go':'go','.rs':'rust','.yml':'yaml','.yaml':'yaml','.xml':'xml','.properties':'properties'}.get(suffix)
  if not path or not language: continue
  blob=subprocess.run(['git','-C',repo,'show',f'{commit}:{path}'],capture_output=True)
  if blob.returncode: raise SystemExit(f'cannot read {path}')
  files.append({'path':path,'language':language,'content_hash':hashlib.sha256(blob.stdout).hexdigest(),'status':'pending','failure_reason':None})
 if not files: raise SystemExit('selected module has no supported files')
 value={'module_id':a.module_id,'module_path':entry['path'],'repository_path':repo,'target_commit':commit,'status':'pending','files':files}; a.output.parent.mkdir(parents=True,exist_ok=True); a.output.write_text(json.dumps(value,indent=2)+'\n',encoding='utf-8'); print(f'Materialized {a.module_id}: {len(files)} files'); return 0
if __name__=='__main__': raise SystemExit(main())
