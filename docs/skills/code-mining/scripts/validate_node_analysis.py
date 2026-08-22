#!/usr/bin/env python3
"""Validate an AI file-level Node analysis ledger before MCP persistence."""
import argparse,json,sys
from pathlib import Path
DECISIONS={'node_created','not_a_node','deduplicated','unresolved'}
def main():
 p=argparse.ArgumentParser();p.add_argument('--analysis',required=True,type=Path);a=p.parse_args();d=json.loads(a.analysis.read_text(encoding='utf-8-sig'));errors=[]
 if d.get('analysis_status')!='completed' or d.get('full_file_read_confirmed') is not True:errors.append('AI must confirm complete file analysis')
 if not isinstance(d.get('decisions'),list) or not d['decisions']:errors.append('decisions must be non-empty')
 node_ids={n.get('node_id') for n in d.get('nodes',[])};seen=set()
 for item in d.get('decisions',[]):
  key=(item.get('source_object'),str(item.get('source_range')))
  if not item.get('source_object') or key in seen:errors.append('decision source must be present and unique')
  seen.add(key)
  if item.get('decision') not in DECISIONS:errors.append('invalid decision')
  if item.get('decision')=='node_created' and item.get('node_id') not in node_ids:errors.append('node_created decision must reference emitted node')
  if item.get('decision')=='unresolved' and not item.get('reason'):errors.append('unresolved decision requires reason')
 if errors:print('\n'.join('ERROR: '+e for e in errors),file=sys.stderr);return 1
 print('AI Node analysis validation passed.');return 0
if __name__=='__main__':raise SystemExit(main())
