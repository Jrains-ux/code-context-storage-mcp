import json, os, subprocess, sys

def test_all_code_mining_tools_against_real_server(tmp_path):
    db=tmp_path/'real.db'; env={**os.environ,'PYTHONPATH':str(__import__('pathlib').Path(__file__).parents[1]/'src')}
    proc=subprocess.Popen([sys.executable,'-m','code_context_storage_mcp.server','--database',str(db)],stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True,env=env)
    proc.stdin.write(json.dumps({'jsonrpc':'2.0','id':'init','method':'initialize','params':{'protocolVersion':'2025-03-26','capabilities':{},'clientInfo':{'name':'test','version':'1'}}})+'\n')
    proc.stdin.flush(); json.loads(proc.stdout.readline())
    proc.stdin.write(json.dumps({'jsonrpc':'2.0','method':'notifications/initialized','params':{}})+'\n'); proc.stdin.flush()
    seq=0
    def call(name,args):
        nonlocal seq
        seq+=1; proc.stdin.write(json.dumps({'jsonrpc':'2.0','id':seq,'method':'tools/call','params':{'name':name,'arguments':args}})+'\n'); proc.stdin.flush()
        response=json.loads(proc.stdout.readline()); assert 'error' not in response, response; return json.loads(response['result']['content'][0]['text'])
    c={'repository_id':'r','target_commit':'c'}
    ev={'evidence_id':'ev','repository_id':'r','evidence_type':'ast_declaration','file_path':'A.java','start_line':1,'end_line':3,'source_revision':'c','extractor':'test'}
    node_a={'node_id':'a','repository_id':'r','kind':'Behavior','sub_kind':'method','name':'a','qualified_name':'A#a','signature':'void a()','file_path':'A.java','start_line':1,'end_line':3,'language':'java','payload':{'declaring_type':'A','parameter_types':[],'return_type':'void'},'evidence_refs':['ev'],'target_commit':'c'}
    node_b={**node_a,'node_id':'b','kind':'Data','sub_kind':'entity','name':'B','qualified_name':'B','file_path':'B.java','payload':{'data_kind':'entity'},'evidence_refs':['ev']}
    assert call('code_facts_validate',{**c,'context':c,'nodes':[node_a,node_b],'evidence':[ev]})['valid']
    assert call('code_facts_commit',{'context':c,'nodes':[node_a,node_b],'evidence':[ev],'idempotency_key':'facts-1'})['committed']
    assert len(call('node_batch_get',{**c,'node_ids':['a','b']})['nodes'])==2
    assert len(call('evidence_batch_get',{**c,'evidence_ids':['ev']})['evidence'])==1
    edge={'edge_id':'e1','repository_id':'r','from_node_id':'a','to_node_id':'b','edge_type':'reads','relation_key':'field','tags':[],'call_sites':[{'file_path':'A.java','start_line':2,'end_line':2}],'semantics':{'summary':'reads data','interaction_role':'read','impact':'uses B'},'evidence_level':'ai_inferred','confidence':0.9,'is_heuristic':True,'evidence_refs':['ev'],'status':'active','stale':False,'target_commit':'c'}
    assert call('edge_validate',{'context':c,'edges':[edge]})['valid']
    assert call('edge_batch_upsert',{'context':c,'edges':[edge],'idempotency_key':'edges-1'})['committed']
    sem={'semantic_id':'s1','node_id':'a','repository_id':'r','summary':'reads data','business_terms':[{'term':'data','normalized_term':'data','match_type':'exact','evidence_refs':['ev']}],'semantic_source':'ai_inferred','evidence_refs':['ev'],'status':'candidate','target_commit':'c'}
    assert call('node_semantic_validate',{'context':c,'semantics':[sem]})['valid']
    semantic_out=call('node_semantic_batch_upsert',{'context':c,'semantics':[sem],'idempotency_key':'sem-1'})
    assert semantic_out['committed'] and semantic_out['fts']['indexed_semantics']==1
    assert call('semantic_fts_rebuild',{**c,'include_statuses':['candidate']})['indexed_semantics']==1
    graph=call('graph_context_get',{**c,'start_node_ids':['a'],'direction':'out','depth':1,'include':['node_semantics','evidence']})
    assert graph['nodes'] and graph['edges'] and graph['node_semantics'] and graph['evidence']
    sync_args={'context':c,'operation_id':'sync-1','baseline_commit':'base','target_commit':'c','changes':[{'status':'A','path':'new.py'}],'scope':{'paths':['.']},'config_version':'v1'}
    assert call('update',sync_args)['status']=='accepted'
    assert call('detect_conflicts',{'context':c,'operation_id':'sync-1'})['status']=='accepted'
    assert call('check_coverage',{'context':c,'operation_id':'sync-1','threshold':1})['passed']
    published=call('publish',{'context':c,'operation_id':'sync-1'})
    assert published['snapshot_id']
    assert call('job',{'context':c,'operation_id':'sync-1'})['status']=='published'
    assert call('status',{'context':c,'operation_id':'sync-1'})['snapshot_id']==published['snapshot_id']
    proc.stdin.close(); proc.terminate(); proc.wait(timeout=5)
