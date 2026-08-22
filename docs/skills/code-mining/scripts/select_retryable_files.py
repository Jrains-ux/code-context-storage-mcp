#!/usr/bin/env python3
"""Emit only failed file stages that remain retryable under the fixed five-attempt policy."""
import argparse,json
from pathlib import Path
def main():
 p=argparse.ArgumentParser();p.add_argument('--manifest',required=True,type=Path);p.add_argument('--output',required=True,type=Path);a=p.parse_args();m=json.loads(a.manifest.read_text(encoding='utf-8'));items=[]
 for f in m.get('files',[]):
  for stage in ('code_status','edge_status','semantic_status'):
   if f.get(stage)=='failed' and f.get('attempt_count',0)<5:items.append({'path':f['path'],'stage':stage,'attempt_count':f.get('attempt_count',0)})
 a.output.write_text(json.dumps({'retryable':items},indent=2)+'\n',encoding='utf-8');print(len(items));return 0
if __name__=='__main__':raise SystemExit(main())
