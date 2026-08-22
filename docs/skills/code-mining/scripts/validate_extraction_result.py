#!/usr/bin/env python3
"""Validate node/evidence staging output before an MCP facts commit."""
import argparse,json,re,sys
from pathlib import Path
REQUIRED={'node_id','repository_id','kind','name','qualified_name','file_path','start_line','end_line','language','payload','evidence_refs','status','stale'}
KINDS={'Contract','Trigger','Behavior','Data','State','Integration'}
PAYLOAD={'Contract':{'contract_kind','protocol','operation'},'Trigger':{'trigger_kind'},'Behavior':{'declaring_type','parameter_types','return_type'},'Data':{'data_kind'},'State':{'state_kind','values'},'Integration':{'integration_kind','protocol'}}
OPTIONAL={'Contract':{'request_schema_ref','response_schema_ref','event_schema_ref','version'},'Trigger':{'http_method','route','topic','consumer_group','schedule','event_type','binding_config_ref'},'Behavior':{'annotations','modifiers','declared_exceptions','transaction_annotation'},'Data':{'fields','table_name','column_mappings','serialization_format','cache_key_pattern','schema_ref'},'State':{'initial_values','terminal_values','declared_transition_refs','state_machine_ref'},'Integration':{'client_type','operation','endpoint_config_ref','topic','timeout_config_ref','retry_config_ref','auth_config_ref'}}
NAMESPACED=re.compile(r'^[a-z][a-z0-9_-]*\.[a-z][a-z0-9_.-]*$')
def main():
 p=argparse.ArgumentParser();p.add_argument('--result',required=True,type=Path);a=p.parse_args();d=json.loads(a.result.read_text(encoding='utf-8-sig'));errors=[];eids={x.get('evidence_id') for x in d.get('evidence',[])}
 for n in d.get('nodes',[]):
  for k in REQUIRED:
   if k not in n or n[k] in (None,'',[]):errors.append('node missing '+k)
  if n.get('kind') not in KINDS:errors.append('invalid node kind')
  elif not PAYLOAD[n['kind']] <= set(n.get('payload',{})):errors.append('node payload incomplete for '+n['kind'])
  elif any(key not in PAYLOAD[n['kind']]|OPTIONAL[n['kind']] and not NAMESPACED.fullmatch(key) for key in n.get('payload',{})):errors.append('node payload has unnamespaced extension for '+n['kind'])
  if n.get('kind')=='Behavior' and any(token in str(n.get('sub_kind','')).lower() for token in ('method','constructor')) and not n.get('signature'):errors.append('method or constructor Behavior node requires signature')
  if n.get('status') not in {'active','deprecated','rejected'}:errors.append('invalid node status')
  if not set(n.get('evidence_refs',[])) <= eids:errors.append('node references unknown evidence')
  if n.get('stale') and not n.get('stale_reason'):errors.append('stale node requires stale_reason')
  if not n.get('stale') and n.get('stale_reason') not in (None,''):errors.append('non-stale node stale_reason')
 for c in d.get('coverage',[]):
  if c['matched'] != c['created']+c['deduplicated']+c['uncovered']:errors.append('coverage invariant failed')
 if errors:print('\n'.join('ERROR: '+x for x in errors),file=sys.stderr);return 1
 print('Extraction result validation passed.');return 0
if __name__=='__main__':raise SystemExit(main())
