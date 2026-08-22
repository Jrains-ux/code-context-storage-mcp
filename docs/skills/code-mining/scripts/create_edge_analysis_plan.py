#!/usr/bin/env python3
"""Create one mandatory AI relationship-analysis unit for every discovered node."""
import argparse,json
from pathlib import Path
def main():
 p=argparse.ArgumentParser();p.add_argument('--extraction-result',required=True,type=Path);p.add_argument('--task-id',required=True);p.add_argument('--output',required=True,type=Path);a=p.parse_args()
 d=json.loads(a.extraction_result.read_text(encoding='utf-8'))
 plan={'task_id':a.task_id,'analysis_units':[{'source_node_id':n['node_id'],'status':'pending','result':None,'reason':None} for n in d.get('nodes',[])]}
 a.output.parent.mkdir(parents=True,exist_ok=True);a.output.write_text(json.dumps(plan,indent=2)+'\n',encoding='utf-8');print(f"Created {len(plan['analysis_units'])} analysis units");return 0
if __name__=='__main__':raise SystemExit(main())
