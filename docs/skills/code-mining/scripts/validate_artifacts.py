#!/usr/bin/env python3
"""Validate Code Mining task and AI edge coverage contracts."""
import argparse,json,sys
from pathlib import Path
MATRIX={('Contract','Behavior'):{'triggers'},('Trigger','Behavior'):{'consumes'},('Behavior','Contract'):{'intercepts'},('Behavior','Behavior'):{'calls','dispatches','implements','overrides','registers'},('Behavior','Data'):{'reads','writes','transforms'},('Behavior','State'):{'uses'},('Behavior','Integration'):{'calls_external','publishes'},('Data','Data'):{'relates','composes'},('Data','State'):{'typed_as'},('State','State'):{'contains'}}
def main():
 p=argparse.ArgumentParser();p.add_argument('--task');p.add_argument('--edge-plan');p.add_argument('--edges');p.add_argument('--semantics');p.add_argument('--node-result');a=p.parse_args(); errors=[]
 node_ids=set(); evidence_ids=set()
 if a.node_result:
  nodes_doc=json.loads(Path(a.node_result).read_text()); node_ids={n.get('node_id') for n in nodes_doc.get('nodes',[])}; evidence_ids={e.get('evidence_id') for e in nodes_doc.get('evidence',[])}
 if a.task:
  d=json.loads(Path(a.task).read_text());
  for f in d.get('files',[]):
   if f.get('max_attempts')!=5: errors.append('max_attempts must be 5')
   if f.get('status')=='completed' and any(f.get(k) not in ('completed','candidate_created') for k in ('code_status','edge_status','semantic_status')): errors.append('completed file has incomplete stage')
 if a.edge_plan:
  d=json.loads(Path(a.edge_plan).read_text());
  seen=set()
  for u in d.get('analysis_units',[]):
   if u.get('status') not in {'analyzed_with_edges','analyzed_no_edge','unresolved'}: errors.append('analysis unit lacks terminal result')
   if not u.get('source_node_id'): errors.append('analysis unit lacks source_node_id')
   elif u['source_node_id'] in seen: errors.append('duplicate analysis unit')
   else: seen.add(u['source_node_id'])
   if node_ids and u.get('source_node_id') not in node_ids: errors.append('analysis unit references unknown node')
  if node_ids and seen != node_ids: errors.append('edge plan must contain exactly one analysis unit per discovered node')
  if a.edges:
   edge_sources={e.get('from_node_id') for e in json.loads(Path(a.edges).read_text())}
   for u in d.get('analysis_units',[]):
    if u.get('status')=='analyzed_with_edges' and u.get('source_node_id') not in edge_sources: errors.append('edge analysis unit has no emitted edge')
 if a.edges:
  for e in json.loads(Path(a.edges).read_text()):
   for k in ('edge_id','from_node_id','to_node_id','edge_type','semantics','evidence_refs','status','stale'): 
    if not e.get(k) and e.get(k) is not False: errors.append('edge missing '+k)
   if e.get('evidence_level')!='ai_inferred' or e.get('is_heuristic') is not True or e.get('status')!='active': errors.append('invalid AI edge state')
   if e.get('edge_type') not in MATRIX.get((e.get('from_kind'),e.get('to_kind')),set()): errors.append('edge violates relation matrix')
   if node_ids and (e.get('from_node_id') not in node_ids or e.get('to_node_id') not in node_ids): errors.append('edge references unknown node')
   if evidence_ids and not set(e.get('evidence_refs',[])) <= evidence_ids: errors.append('edge references unknown evidence')
   if not isinstance(e.get('confidence'),(int,float)) or not 0 <= e['confidence'] <= 1: errors.append('edge confidence must be 0..1')
   semantic=e.get('semantics')
   if not isinstance(semantic,dict) or any(not semantic.get(k) for k in ('summary','interaction_role','impact')): errors.append('edge semantics incomplete')
   if e.get('edge_type') in {'calls','dispatches','reads','writes','transforms','calls_external','publishes'} and not e.get('call_sites'): errors.append('edge call_sites required')
   if e.get('stale') is True and not e.get('stale_reason'): errors.append('stale edge requires stale_reason')
   if e.get('stale') is False and e.get('stale_reason') not in (None,''): errors.append('non-stale edge cannot have stale_reason')
 if a.semantics:
  for item in json.loads(Path(a.semantics).read_text()):
   for key in ('semantic_id','node_id','summary','business_terms','semantic_source','evidence_refs','status'):
    if key not in item or item[key] in (None,'',[]): errors.append('semantic missing '+key)
   if item.get('semantic_source')!='ai_inferred' or item.get('status')!='candidate': errors.append('invalid Code Mining semantic state')
   if node_ids and item.get('node_id') not in node_ids: errors.append('semantic references unknown node')
   if evidence_ids and not set(item.get('evidence_refs',[])) <= evidence_ids: errors.append('semantic references unknown evidence')
   if not isinstance(item.get('business_terms'),list) or any(not isinstance(term,dict) or not term.get('term') or not term.get('normalized_term') or not term.get('evidence_refs') for term in item.get('business_terms',[])): errors.append('semantic business_terms invalid')
   if item.get('stale_reason') and item.get('status')!='stale': errors.append('semantic stale_reason invalid')
 if errors:
  print('\n'.join('ERROR: '+x for x in errors),file=sys.stderr);return 1
 print('Code Mining artifact validation passed.');return 0
if __name__=='__main__': raise SystemExit(main())
