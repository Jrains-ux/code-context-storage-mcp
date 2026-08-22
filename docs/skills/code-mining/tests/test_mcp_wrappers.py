import json, subprocess, sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def run(*args): return subprocess.run([sys.executable,*args],capture_output=True,text=True)
def test_build_request(tmp_path):
 args=tmp_path/'args.json'; out=tmp_path/'request.json'; args.write_text(json.dumps({'context':{'repository_id':'r','target_commit':'c'},'nodes':[],'evidence':[]}))
 r=run(str(ROOT/'scripts/build_mcp_request.py'),'--tool','code_facts_validate','--arguments',str(args),'--output',str(out)); assert r.returncode==0
 req=json.loads(out.read_text()); assert req['method']=='tools/call' and req['params']['name']=='code_facts_validate'
def test_build_rejects_missing(tmp_path):
 args=tmp_path/'args.json'; out=tmp_path/'request.json'; args.write_text('{}')
 r=run(str(ROOT/'scripts/build_mcp_request.py'),'--tool','edge_batch_upsert','--arguments',str(args),'--output',str(out)); assert r.returncode!=0
