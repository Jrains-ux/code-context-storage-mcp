import argparse,json,sys
from .store import Store
from .contracts import TOOLS
from .validators import *
DESC={n:n.replace('_',' ') for n in TOOLS}
def schema(name):
 c={'type':'object','required':[],'properties':{}}
 if name in ('code_facts_validate','code_facts_commit'): c['required']=['context']; c['properties']={'context':{'type':'object','required':['repository_id','target_commit']},'nodes':{'type':'array','items':{'type':'object'}},'evidence':{'type':'array','items':{'type':'object'}},'idempotency_key':{'type':'string'}}
 elif name in ('edge_validate','edge_batch_upsert'): c['required']=['context','edges']; c['properties']={'context':{'type':'object','required':['repository_id','target_commit']},'edges':{'type':'array','items':{'type':'object'}},'idempotency_key':{'type':'string'}}
 elif name in ('node_semantic_validate','node_semantic_batch_upsert'): c['required']=['context','semantics']; c['properties']={'context':{'type':'object','required':['repository_id','target_commit']},'semantics':{'type':'array','items':{'type':'object'}},'idempotency_key':{'type':'string'}}
 elif name=='graph_context_get': c['required']=['repository_id','target_commit','start_node_ids']; c['properties']={'repository_id':{'type':'string'},'target_commit':{'type':'string'},'start_node_ids':{'type':'array'},'direction':{'enum':['out','in','both']},'depth':{'type':'integer'},'edge_types':{'type':'array'},'node_budget':{'type':'integer'},'edge_budget':{'type':'integer'},'include':{'type':'array'}}
 elif name=='node_batch_get': c['required']=['repository_id','target_commit','node_ids']; c['properties']={'repository_id':{'type':'string'},'target_commit':{'type':'string'},'node_ids':{'type':'array','items':{'type':'string'}},'file_path':{'type':'string'}}
 elif name=='semantic_fts_rebuild': c['required']=['repository_id','target_commit']; c['properties']={'repository_id':{'type':'string'},'target_commit':{'type':'string'},'include_statuses':{'type':'array','items':{'enum':['candidate','accepted']}}}
 elif name=='business_candidates_validate': c['required']=['context','candidates']; c['properties']={'context':{'type':'object','required':['repository_id','target_commit']},'candidates':{'type':'array','items':{'type':'object'}}}
 elif name=='business_directory_batch_upsert': c['required']=['context','scopes','domains','concepts']; c['properties']={'context':{'type':'object','required':['repository_id','target_commit']},'scopes':{'type':'array'},'domains':{'type':'array'},'concepts':{'type':'array'},'idempotency_key':{'type':'string'}}
 elif name=='business_contexts_batch_upsert': c['required']=['context','contexts']; c['properties']={'context':{'type':'object','required':['repository_id','target_commit']},'contexts':{'type':'array'},'idempotency_key':{'type':'string'}}
 elif name in ('business_mappings_validate','business_mappings_batch_upsert'): c['required']=['context','mappings']; c['properties']={'context':{'type':'object','required':['repository_id','target_commit']},'mappings':{'type':'array'},'idempotency_key':{'type':'string'}}
 elif name=='business_coverage_record': c['required']=['context','coverage']; c['properties']={'context':{'type':'object','required':['repository_id','target_commit']},'coverage':{'type':'object'},'idempotency_key':{'type':'string'}}
 else: c['required']=['repository_id','target_commit','evidence_ids']; c['properties']={'repository_id':{'type':'string'},'target_commit':{'type':'string'},'evidence_ids':{'type':'array','items':{'type':'string'}},'include_snippet':{'type':'boolean'}}
 return c
def handle(s,name,a):
 if name not in TOOLS: raise ValidationError('unknown tool','unknown_tool')
 if name in ('code_facts_validate','code_facts_commit'):
  c=a['context'];context(c); ns=a.get('nodes',[]); es=a.get('evidence',[]); [validate_evidence(e,c) for e in es]; [validate_node(n,c) for n in ns]; refs={x for n in ns for x in n['evidence_refs']}; missing=refs-{e['evidence_id'] for e in es};
  if missing: raise ValidationError('evidence_refs must be closed',details={'missing':sorted(missing)})
  result={'valid':True,'node_count':len(ns),'evidence_count':len(es),'errors':[],'warnings':[]}
  if name.endswith('commit'):
   key=a.get('idempotency_key'); old=s.idem(key) if key else None
   if old:return {**old,'idempotent_replay':True}
   s.atomic_facts(ns,es); result={'committed':True,'node_ids':[n['node_id'] for n in ns],'evidence_ids':[e['evidence_id'] for e in es],'idempotent_replay':False};
   if key:s.save_idem(key,result)
  return result
 if name in ('edge_validate','edge_batch_upsert'):
  c=a['context'];context(c); km=s.node_kind_map(c); [validate_edge(e,c,km) for e in a['edges']]; result={'valid':True,'accepted_edge_ids':[e['edge_id'] for e in a['edges']],'rejected':[]}
  if name.endswith('upsert'):
   key=a.get('idempotency_key'); old=s.idem(key) if key else None
   if old:return {**old,'idempotent_replay':True}
   s.atomic_edges(a['edges']); result={'committed':True,'edge_ids':[e['edge_id'] for e in a['edges']],'rejected':[],'idempotent_replay':False};
   if key:s.save_idem(key,result)
  return result
 if name in ('node_semantic_validate','node_semantic_batch_upsert'):
  c=a['context'];context(c); ids={n['node_id'] for n in s.nodes(c)}; [validate_semantic(x,c,ids) for x in a['semantics']]; result={'valid':True,'accepted_semantic_ids':[x['semantic_id'] for x in a['semantics']],'errors':[]}
  if name.endswith('upsert'):
   key=a.get('idempotency_key'); old=s.idem(key) if key else None
   if old:return {**old,'idempotent_replay':True}
   s.atomic_semantics(a['semantics']); fts=s.rebuild_fts(c['repository_id'],c['target_commit']); result={'committed':True,'semantic_ids':[x['semantic_id'] for x in a['semantics']],'fts':fts,'idempotent_replay':False};
   if key:s.save_idem(key,result)
  return result
 if name=='business_candidates_validate':
  c=a['context'];context(c); evidence_ids=s.evidence_ids(c)
  for candidate in a['candidates']:
   if candidate.get('repository_id')!=c['repository_id'] or candidate.get('target_commit')!=c['target_commit']: raise ValidationError('candidate version context mismatch','version_mismatch')
   if not set(candidate.get('evidence_refs',[])) <= evidence_ids: raise ValidationError('candidate evidence_refs must exist','not_found')
  return {'valid':True,'candidate_count':len(a['candidates']),'unresolved':[]}
 if name=='business_directory_batch_upsert':
  c=a['context'];context(c); directory={key:a[key] for key in ('scopes','domains','concepts')};validate_business_directory(directory,c,s.evidence_ids(c)); key=a.get('idempotency_key');old=s.idem(key) if key else None
  if old:return {**old,'idempotent_replay':True}
  s.atomic_business_directory(directory);result={'committed':True,'scope_ids':[x['scope_id'] for x in directory['scopes']],'domain_ids':[x['domain_id'] for x in directory['domains']],'concept_ids':[x['concept_id'] for x in directory['concepts']],'idempotent_replay':False}
  if key:s.save_idem(key,result)
  return result
 if name=='business_contexts_batch_upsert':
  c=a['context'];context(c);directory=s.business_directory(c);concept_ids={x['concept_id'] for x in directory['concepts']};validate_business_contexts(a['contexts'],c,concept_ids,s.evidence_ids(c));key=a.get('idempotency_key');old=s.idem(key) if key else None
  if old:return {**old,'idempotent_replay':True}
  s.atomic_business_contexts(a['contexts']);result={'committed':True,'context_ids':[x['context_id'] for x in a['contexts']],'idempotent_replay':False}
  if key:s.save_idem(key,result)
  return result
 if name in ('business_mappings_validate','business_mappings_batch_upsert'):
  c=a['context'];context(c);directory=s.business_directory(c);directory_ids={key:{item[key[:-1]+'_id'] for item in directory[key]} for key in ('scopes','domains','concepts')};context_ids={item['context_id'] for item in s.business_contexts(c)};node_ids={item['node_id'] for item in s.nodes(c)};edge_ids=s.edge_ids(c);evidence_ids=s.evidence_ids(c)
  for mapping in a['mappings']:validate_business_mapping(mapping,c,directory_ids,context_ids,node_ids,edge_ids,evidence_ids)
  if name=='business_mappings_validate':return {'valid':True,'mapping_ids':[x['mapping_id'] for x in a['mappings']],'errors':[]}
  key=a.get('idempotency_key');old=s.idem(key) if key else None
  if old:return {**old,'idempotent_replay':True}
  s.atomic_business_mappings(a['mappings']);result={'committed':True,'mapping_ids':[x['mapping_id'] for x in a['mappings']],'idempotent_replay':False}
  if key:s.save_idem(key,result)
  return result
 if name=='business_coverage_record':
  c=a['context'];context(c);validate_business_coverage(a['coverage'],c);key=a.get('idempotency_key');old=s.idem(key) if key else None
  if old:return {**old,'idempotent_replay':True}
  s.record_business_coverage(a['coverage']);result={'coverage_id':a['coverage']['coverage_id'],'status':'recorded','idempotent_replay':False}
  if key:s.save_idem(key,result)
  return result
 if name=='semantic_fts_rebuild':
  c={'repository_id':a['repository_id'],'target_commit':a['target_commit']}
  return s.rebuild_fts(c['repository_id'],c['target_commit'],a.get('include_statuses')) | c
 if name=='node_batch_get':
  c={'repository_id':a['repository_id'],'target_commit':a['target_commit']}; rows=s.nodes(c,a['node_ids'],a.get('file_path')); found={x['node_id'] for x in rows}; return {'nodes':rows,'missing_node_ids':[x for x in a['node_ids'] if x not in found],'target_commit':c['target_commit']}
 if name=='evidence_batch_get':
  c={'repository_id':a['repository_id'],'target_commit':a['target_commit']}; rows=s.evidence(c,a['evidence_ids']); found={x['evidence_id'] for x in rows};
  if not a.get('include_snippet'):
   for x in rows:x.pop('snippet',None)
  return {'evidence':rows,'missing_evidence_ids':[x for x in a['evidence_ids'] if x not in found],'target_commit':c['target_commit']}
 c={'repository_id':a['repository_id'],'target_commit':a['target_commit']}; ns,es,tr=s.graph(c,a['start_node_ids'],a.get('direction','out'),a.get('depth',1),a.get('edge_types'),a.get('node_budget',100),a.get('edge_budget',200)); ids=[n['node_id'] for n in ns]; sem=s.semantics(c,ids) if 'node_semantics' in a.get('include',[]) else []; ev_ids={x for n in ns for x in n.get('evidence_refs',[])}; ev=s.evidence(c,list(ev_ids)) if 'evidence' in a.get('include',[]) else []; return {'nodes':ns,'edges':es,'node_semantics':sem,'evidence':ev,'truncated':tr,'target_commit':c['target_commit']}
def main(argv=None):
 p=argparse.ArgumentParser();p.add_argument('--database',default='.data/context.db');s=Store(p.parse_args(argv).database)
 try:
  for line in sys.stdin:
   rid=None
   try:
    req=json.loads(line);rid=req.get('id');m=req.get('method')
    if m=='initialize':r={'protocolVersion':'2025-03-26','capabilities':{'tools':{}},'serverInfo':{'name':'code-context-storage-mcp','version':'0.2.0'}}
    elif m=='tools/list':r={'tools':[{'name':n,'description':DESC[n],'inputSchema':schema(n)} for n in TOOLS]}
    elif m=='tools/call':
     pms=req.get('params',{}); out=handle(s,pms.get('name'),pms.get('arguments',{}));r={'content':[{'type':'text','text':json.dumps(out,ensure_ascii=False)}]}
    else:raise ValidationError('method not found','method_not_found')
    print(json.dumps({'jsonrpc':'2.0','id':rid,'result':r},ensure_ascii=False),flush=True)
   except Exception as e:
    print(json.dumps({'jsonrpc':'2.0','id':rid,'error':{'code':getattr(e,'code','invalid_request'),'message':str(e),'retryable':getattr(e,'retryable',False),'details':getattr(e,'details',{})}},ensure_ascii=False),flush=True)
 finally:s.close()
if __name__=='__main__':main()
