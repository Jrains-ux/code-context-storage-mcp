import json, sqlite3
from pathlib import Path
from .entities import (
 EvidenceRecord, NodeRecord, EdgeRecord, SemanticRecord, BusinessScopeRecord,
 BusinessDomainRecord, BusinessConceptRecord, BusinessDirectoryRecord,
 BusinessContextRecord, BusinessMappingRecord, BusinessCoverageRecord,
)
ROOT=Path(__file__).resolve().parents[2]
class Store:
 def __init__(self,database):
  Path(database).parent.mkdir(parents=True,exist_ok=True); self.db=sqlite3.connect(database, timeout=30, check_same_thread=False); self.db.row_factory=sqlite3.Row; self.db.execute('PRAGMA foreign_keys=ON')
  for migration in sorted((ROOT/'migrations').glob('*.sql')):
   if migration.name == '005_semantic_lifecycle.sql' and 'stale' in {row[1] for row in self.db.execute('PRAGMA table_info(node_semantic)')}: continue
   if migration.name in {'005_mcp_tool_lifecycle.sql', '006_protocol_hardening.sql'}:
    table_columns = {}
    for table in ('biz_mapping', 'snapshot_catalog', 'idempotency_request'):
     table_columns[table] = {row[1] for row in self.db.execute(f'PRAGMA table_info({table})')}
    columns={row[1] for row in self.db.execute('PRAGMA table_info(idempotency_request)')}
    for statement in migration.read_text(encoding='utf-8').split(';'):
     statement=statement.strip()
     if not statement: continue
     if statement.upper().startswith('ALTER TABLE'):
      table=statement.split()[2]
      column=statement.split('ADD COLUMN', 1)[1].strip().split()[0]
      if column in table_columns.get(table, columns): continue
      table_columns.setdefault(table, columns).add(column)
     self.db.execute(statement)
   else:
    self.db.executescript(migration.read_text(encoding='utf-8'))
  self.db.commit()
 def close(self): self.db.close()
 enc=staticmethod(lambda v: json.dumps(v,ensure_ascii=False,sort_keys=True))
 def dec(self,row):
  d=dict(row)
  for k,v in list(d.items()):
   if k.endswith('_json') and isinstance(v,str): d[k[:-5]]=json.loads(v); d.pop(k,None)
  return d
 def _insert(self,table,r,key):
  aliases={'payload':'payload_json','evidence_refs':'evidence_refs_json','tags':'tags_json','call_sites':'call_sites_json','semantics':'semantics_json','business_terms':'business_terms_json','aliases':'aliases_json','entry_rules':'entry_rules_json','preconditions':'preconditions_json','trigger':'trigger_json','state_changes':'state_changes_json','data_changes':'data_changes_json','side_effects':'side_effects_json','related_mappings':'related_mappings_json','nodes':'nodes_json','edges':'edges_json','source_read_refs':'source_read_refs_json','trigger_node_ids':'trigger_node_ids_json','report':'report_json','depends_on':'depends_on_json','node_ids':'node_ids_json','edge_ids':'edge_ids_json','scope':'scope_json','changes':'changes_json','metadata':'metadata_json','error':'error_json'}
  r={aliases.get(k,k):v for k,v in r.items()}
  allowed={x[1] for x in self.db.execute(f'PRAGMA table_info({table})')}; r={k:v for k,v in r.items() if k in allowed}
  for k in list(r):
   if k.endswith('_json') and not isinstance(r[k],str): r[k]=self.enc(r[k])
  keys=(key,) if isinstance(key,str) else tuple(key); cols=list(r); marks=','.join('?'*len(cols)); updates=','.join(f'{c}=excluded.{c}' for c in cols if c not in keys)
  colsql=','.join(cols)
  self.db.execute(f"INSERT INTO {table} ({colsql}) VALUES ({marks}) ON CONFLICT({','.join(keys)}) DO UPDATE SET {updates}",[r[c] for c in cols]); return r[key] if isinstance(key,str) else tuple(r[item] for item in key)
 def atomic_facts(self,nodes,evidence):
  with self.db:
   for e in evidence:self._insert('evidence',e,'evidence_id')
   for n in nodes:self._insert('node',n,'node_id')
 def save_code_facts(self,nodes,evidence): self.atomic_facts([item.to_record() for item in nodes],[item.to_record() for item in evidence])
 def save_evidence(self,evidence):
  with self.db:self._insert('evidence',evidence.to_record(),'evidence_id')
 def save_node(self,node):
  with self.db:self._insert('node',node.to_record(),'node_id')
 def atomic_edges(self,edges):
  with self.db:
   for e in edges:self._insert('edge',e,'edge_id')
 def save_edges(self,edges): self.atomic_edges([item.to_record() for item in edges])
 def save_edge(self,edge): self.save_edges((edge,))
 def atomic_semantics(self,ss):
  with self.db:
   for s in ss:self._insert('node_semantic',s,'semantic_id')
 def save_semantics(self,semantics): self.atomic_semantics([item.to_record() for item in semantics])
 def save_semantic(self,semantic): self.save_semantics((semantic,))
 def atomic_business_directory(self,directory):
  with self.db:
   for record in directory['scopes']:self._insert('business_scope',record,'scope_id')
   for record in directory['domains']:self._insert('business_domain',record,'domain_id')
   for record in directory['concepts']:self._insert('business_concept',record,'concept_id')
 def save_business_directory(self,scopes,domains,concepts): self.atomic_business_directory({'scopes':[item.to_record() for item in scopes],'domains':[item.to_record() for item in domains],'concepts':[item.to_record() for item in concepts]})
 def atomic_business_contexts(self,contexts):
  with self.db:
   for record in contexts:self._insert('business_context',record,'context_id')
 def save_business_contexts(self,contexts): self.atomic_business_contexts([item.to_record() for item in contexts])
 def atomic_business_mappings(self,mappings):
  with self.db:
   for mapping in mappings:
    self._insert('biz_mapping',{key:value for key,value in mapping.items() if key!='steps'},'mapping_id')
    self.db.execute('DELETE FROM biz_mapping_step WHERE mapping_id=?',(mapping['mapping_id'],))
    for step in sorted(mapping['steps'],key=lambda item:item['order']):
     self._insert('biz_mapping_step',{**step,'mapping_id':mapping['mapping_id'],'step_order':step['order']},('mapping_id','step_id'))
 def save_business_mapping(self,mapping): self.atomic_business_mappings([mapping.to_record()])
 def record_business_coverage(self,coverage):
  with self.db:self._insert('business_coverage',coverage,'coverage_id')
  return coverage['coverage_id']
 def save_business_coverage(self,coverage): return self.record_business_coverage(coverage.to_record())
 def upsert(self,table,record):
  return self._insert(table,record,{'node':'node_id','edge':'edge_id','evidence':'evidence_id','node_semantic':'semantic_id'}[table])
 def rebuild_fts(self,repository_id,target_commit,include_statuses=None):
  return self.semantic_term_rebuild(repository_id, target_commit, include_statuses)
 def semantic_term_rebuild(self,repository_id,target_commit,include_statuses=None):
  statuses=tuple(include_statuses or ('accepted',))
  if not statuses: raise ValueError('include_statuses must not be empty')
  placeholders=','.join('?'*len(statuses))
  with self.db:
   before=self.db.execute('SELECT COUNT(*) FROM semantic_term_index WHERE repository_id=? AND target_commit=?',(repository_id,target_commit)).fetchone()[0]
   self.db.execute('DELETE FROM semantic_term_index WHERE repository_id=? AND target_commit=?',(repository_id,target_commit))
   rows=self.db.execute(f'''SELECT s.business_terms_json,s.node_id,s.semantic_id,s.status,s.semantic_source
     FROM node_semantic s JOIN node n ON n.node_id=s.node_id
     WHERE s.repository_id=? AND s.target_commit=? AND s.status IN ({placeholders}) AND s.stale=0 AND n.stale=0''',(repository_id,target_commit,*statuses))
   entries=[]
   for row in rows:
    for term in json.loads(row[0]):
     normalized=(term.get('normalized_term') or term.get('term') or '').strip().lower()
     if not normalized: continue
     entries.append((repository_id,target_commit,normalized,term.get('concept_id'),row[1],row[2],row[3],row[4]))
   self.db.executemany('INSERT OR IGNORE INTO semantic_term_index (repository_id,target_commit,normalized_term,concept_id,node_id,semantic_id,semantic_status,semantic_source) VALUES (?,?,?,?,?,?,?,?)',entries)
   after=self.db.execute('SELECT COUNT(*) FROM semantic_term_index WHERE repository_id=? AND target_commit=?',(repository_id,target_commit)).fetchone()[0]
  return {'indexed_semantics':len({entry[5] for entry in entries}),'indexed_terms':len({entry[2] for entry in entries}),'indexed_entries':after,'removed_entries':max(0,before-after)}
 def semantic_term_search(self,repository_id,target_commit,term,limit=20):
  rows=self.db.execute('SELECT normalized_term,concept_id,node_id,semantic_id,semantic_status,semantic_source FROM semantic_term_index WHERE repository_id=? AND target_commit=? AND normalized_term LIKE ? ORDER BY rowid LIMIT ?',(repository_id,target_commit,'%'+term+'%',limit))
  return [dict(row) for row in rows]
 def semantic_terms(self,c,terms,concept_id=None,node_ids=None,statuses=None,limit=20):
  terms=[term.strip().lower() for term in terms if isinstance(term,str) and term.strip()]
  statuses=tuple(statuses or ('accepted',))
  if not terms or not statuses:return []
  status_marks=','.join('?'*len(statuses)); clauses=['repository_id=?','target_commit=?',f'semantic_status IN ({status_marks})']; base=[c['repository_id'],c['target_commit'],*statuses]
  if concept_id: clauses.append('concept_id=?'); base.append(concept_id)
  if node_ids:
   clauses.append(f"node_id IN ({','.join('?'*len(node_ids))})"); base.extend(node_ids)
  result=[]; seen=set()
  for term in terms:
   query='''SELECT s.business_terms_json,s.node_id,s.semantic_id,s.status,s.semantic_source
     FROM node_semantic s JOIN node n ON n.node_id=s.node_id
     WHERE s.repository_id=? AND s.target_commit=? AND s.status IN (''' + status_marks + ''') AND s.stale=0 AND n.stale=0'''
   for row in self.db.execute(query,[c['repository_id'],c['target_commit'],*statuses]):
    for entry in json.loads(row[0]):
     normalized=(entry.get('normalized_term') or entry.get('term') or '').strip().lower()
     if term not in normalized or (concept_id and entry.get('concept_id') != concept_id) or (node_ids and row[1] not in node_ids): continue
     item={'normalized_term':normalized,'concept_id':entry.get('concept_id'),'node_id':row[1],'semantic_id':row[2],'semantic_status':row[3],'semantic_source':row[4]}; key=(item['node_id'],item['semantic_id'])
     if key in seen: continue
     seen.add(key); item['query_term']=term; result.append(item)
     if len(result)>=limit:return result
  return result
 def search(self,repository_id,term,limit=20):
  rows=self.db.execute('SELECT normalized_term,concept_id,node_id,semantic_id,semantic_status,semantic_source FROM semantic_term_index WHERE repository_id=? AND normalized_term LIKE ? ORDER BY rowid LIMIT ?',(repository_id,'%'+term+'%',limit))
  return [dict(row) for row in rows]
 def traverse(self,node_ids,depth=1,direction='out',limit=100):
  row=self.db.execute('SELECT repository_id,target_commit FROM node WHERE node_id=?',(node_ids[0],)).fetchone()
  if not row:return []
  result=self.graph({'repository_id':row['repository_id'],'target_commit':row['target_commit']},node_ids,direction,depth,node_budget=100,edge_budget=limit)
  return result['edges']
 def get_idempotency(self,tool_name,repository_id,target_commit,client_key):
  row=self.db.execute('SELECT payload_sha256,result_json FROM idempotency_request WHERE tool_name=? AND repository_id=? AND target_commit=? AND client_key=?',(tool_name,repository_id,target_commit,client_key)).fetchone()
  return {'payload_sha256':row['payload_sha256'],'result':json.loads(row['result_json'])} if row else None
 def put_idempotency(self,tool_name,repository_id,target_commit,client_key,payload_sha256,result):
  with self.db:
   self.db.execute('INSERT INTO idempotency_request(tool_name,repository_id,target_commit,client_key,payload_sha256,result_json) VALUES (?,?,?,?,?,?) ON CONFLICT(tool_name,repository_id,target_commit,client_key) DO UPDATE SET payload_sha256=excluded.payload_sha256,result_json=excluded.result_json',(tool_name,repository_id,target_commit,client_key,payload_sha256,self.enc(result)))
 def create_sync_operation(self,operation):
  existing=self.sync_operation(operation['operation_id'])
  if existing:
   comparable=('repository_id','baseline_commit','target_commit','scope','config_version','changes')
   if any(existing[key] != operation[key] for key in comparable): raise ValueError('operation_id was used with a different payload')
   return existing
  with self.db:
   self._insert('sync_operation',{**operation,'status':'accepted'},'operation_id')
   for change in operation['changes']:
    self._insert('sync_changed_file',{**change,'operation_id':operation['operation_id'],'repository_id':operation['repository_id'],'baseline_commit':operation['baseline_commit'],'target_commit':operation['target_commit'],'status':'accepted'},('operation_id','file_path'))
  return self.sync_operation(operation['operation_id'])
 def sync_operation(self,operation_id):
  row=self.db.execute('SELECT * FROM sync_operation WHERE operation_id=?',(operation_id,)).fetchone()
  return self.dec(row) if row else None
 def sync_changes(self,operation_id):
  return [self.dec(row) for row in self.db.execute('SELECT * FROM sync_changed_file WHERE operation_id=? ORDER BY rowid',(operation_id,))]
 def sync_operation_for_context(self,operation_id,c):
  operation=self.sync_operation(operation_id)
  if not operation or operation['repository_id'] != c['repository_id'] or operation['target_commit'] != c['target_commit']: return None
  return operation
 def sync_stale_mappings(self,c):
  return [row[0] for row in self.db.execute("SELECT mapping_id FROM biz_mapping WHERE repository_id=? AND target_commit=? AND status='stale'",(c['repository_id'],c['target_commit']))]
 def update_sync_status(self,operation_id,status,error=None):
  with self.db:
   self.db.execute('UPDATE sync_operation SET status=?,error_json=?,updated_at=CURRENT_TIMESTAMP WHERE operation_id=?',(status,self.enc(error) if error is not None else None,operation_id))
  return self.sync_operation(operation_id)
 def create_sync_snapshot(self,snapshot):
  with self.db:
   self._insert('sync_snapshot',snapshot,'snapshot_id')
  return snapshot
 def sync_snapshot(self,operation_id):
  row=self.db.execute('SELECT * FROM sync_snapshot WHERE operation_id=? ORDER BY created_at DESC LIMIT 1',(operation_id,)).fetchone()
  return self.dec(row) if row else None
 def sync_operations(self,c):
  return [self.dec(row) for row in self.db.execute('SELECT * FROM sync_operation WHERE repository_id=? AND target_commit=? ORDER BY created_at DESC',(c['repository_id'],c['target_commit']))]
 def create_analysis_run(self,operation_id,run):
  operation=self.sync_operation(operation_id)
  if not operation: raise ValueError('sync operation not found')
  if run['repository_id'] != operation['repository_id'] or run['target_commit'] != operation['target_commit']:
   raise ValueError('analysis run version context mismatch')
  with self.db:
   self.db.execute('''INSERT INTO analysis_run
    (run_id,operation_id,repository_id,baseline_commit,target_commit,scope_json,config_version,status,phase,progress_json,error_json,checkpoint_id)
    VALUES (?,?,?,?,?,?,?,?,?,?,?,?)
    ON CONFLICT(operation_id,target_commit) DO NOTHING''',
    (run['run_id'],operation_id,run['repository_id'],run['baseline_commit'],run['target_commit'],
     self.enc(run['scope']),run['config_version'],run.get('status','pending'),run.get('phase','awaiting_artifacts'),
     self.enc(run.get('progress',{})),self.enc(run['error']) if run.get('error') is not None else None,run.get('checkpoint_id')))
  return self.analysis_run_for_operation(operation_id)
 def analysis_run(self,run_id):
  row=self.db.execute('SELECT * FROM analysis_run WHERE run_id=?',(run_id,)).fetchone()
  return self.dec(row) if row else None
 def analysis_run_for_operation(self,operation_id):
  row=self.db.execute('SELECT * FROM analysis_run WHERE operation_id=? ORDER BY created_at DESC LIMIT 1',(operation_id,)).fetchone()
  return self.dec(row) if row else None
 def update_analysis_run(self,run_id,status,phase='updated',progress=None,error=None,checkpoint_id=None,checkpoint=None):
  progress = progress if progress is not None else (checkpoint or {})
  if checkpoint is not None: checkpoint_id=checkpoint
  allowed={'pending':{'running'},'running':{'completed','failed','cancelled'},'failed':{'running'},'completed':set(),'cancelled':set()}
  current=self.analysis_run(run_id)
  if not current: raise ValueError('analysis run not found')
  if status != current['status'] and status not in allowed.get(current['status'],set()):
   from .validators import ValidationError
   raise ValidationError('invalid analysis run state transition','INVALID_STATE_TRANSITION',{'from':current['status'],'to':status})
  with self.db:
   self.db.execute('''UPDATE analysis_run SET status=?,phase=?,progress_json=?,error_json=?,checkpoint_id=?,
    started_at=CASE WHEN ?='running' AND started_at IS NULL THEN CURRENT_TIMESTAMP ELSE started_at END,
    completed_at=CASE WHEN ? IN ('completed','failed','cancelled') THEN CURRENT_TIMESTAMP ELSE completed_at END,
    updated_at=CURRENT_TIMESTAMP WHERE run_id=?''',
    (status,phase,self.enc(progress),self.enc(error) if error is not None else None,checkpoint_id,status,status,run_id))
  return self.analysis_run(run_id)
 def create_artifact_manifest(self,manifest,items):
  run=self.analysis_run(manifest['run_id'])
  if not run: raise ValueError('analysis run not found')
  if any(manifest.get(k) != run.get(k) for k in ('repository_id','target_commit','config_version')):
   raise ValueError('manifest version context mismatch')
  with self.db:
   self.db.execute('''INSERT INTO artifact_manifest
    (manifest_id,run_id,repository_id,target_commit,scope_json,config_version,parser_version,artifact_counts_json,coverage_json,validation_errors_json,status,manifest_hash,truncation_json)
    VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)
    ON CONFLICT(run_id,target_commit) DO UPDATE SET manifest_id=excluded.manifest_id,
    scope_json=excluded.scope_json,config_version=excluded.config_version,parser_version=excluded.parser_version,
    artifact_counts_json=excluded.artifact_counts_json,coverage_json=excluded.coverage_json,
    validation_errors_json=excluded.validation_errors_json,status=excluded.status,
    manifest_hash=excluded.manifest_hash,truncation_json=excluded.truncation_json''',
    (manifest['manifest_id'],manifest['run_id'],manifest['repository_id'],manifest['target_commit'],self.enc(manifest['scope']),
     manifest['config_version'],manifest.get('parser_version','unknown'),self.enc(manifest.get('artifact_counts',{})),
     self.enc(manifest.get('coverage',{})),self.enc(manifest.get('validation_errors',[])),manifest.get('status','staging'),manifest['manifest_hash'],self.enc(manifest.get('truncation',{}))))
   for item in items:
    self.db.execute('''INSERT INTO artifact_item
      (manifest_id,artifact_id,artifact_type,object_id,file_path,content_hash,status,error_json,source_revision)
      VALUES (?,?,?,?,?,?,?,?,?) ON CONFLICT(manifest_id,artifact_id) DO UPDATE SET
      artifact_type=excluded.artifact_type,object_id=excluded.object_id,file_path=excluded.file_path,
      content_hash=excluded.content_hash,status=excluded.status,error_json=excluded.error_json,source_revision=excluded.source_revision''',
      (manifest['manifest_id'],item['artifact_id'],item['artifact_type'],item['object_id'],item.get('file_path'),item.get('content_hash'),
       item['status'],self.enc(item['error']) if item.get('error') is not None else None,item['source_revision']))
  return self.artifact_manifest(manifest['manifest_id'])
 def artifact_manifest(self,manifest_id):
  row=self.db.execute('SELECT * FROM artifact_manifest WHERE manifest_id=?',(manifest_id,)).fetchone()
  return self.dec(row) if row else None
 def artifact_items(self,manifest_id):
  return [self.dec(row) for row in self.db.execute('SELECT * FROM artifact_item WHERE manifest_id=? ORDER BY artifact_id',(manifest_id,))]
 def create_stale_event(self,event):
  with self.db:
   self.db.execute('''INSERT INTO stale_event(event_id,operation_id,repository_id,baseline_commit,target_commit,change_kind,file_path,previous_file_path,reason,affected_objects_json)
    VALUES (?,?,?,?,?,?,?,?,?,?) ON CONFLICT(event_id) DO NOTHING''',
    (event['event_id'],event['operation_id'],event['repository_id'],event['baseline_commit'],event['target_commit'],event['change_kind'],
     event['file_path'],event.get('previous_file_path'),event['reason'],self.enc(event.get('affected_objects',[]))))
  row=self.db.execute('SELECT * FROM stale_event WHERE event_id=?',(event['event_id'],)).fetchone()
  return self.dec(row)
 def mark_stale_for_event(self,event):
  paths=[event['file_path']]
  if event.get('previous_file_path'): paths.append(event['previous_file_path'])
  marks=','.join('?'*len(paths)); args=[event['repository_id'],event['target_commit'],*paths]
  node_ids=[row[0] for row in self.db.execute(f'SELECT node_id FROM node WHERE repository_id=? AND target_commit=? AND file_path IN ({marks})',args)]
  edge_ids=[]
  if node_ids:
   nm=','.join('?'*len(node_ids))
   edge_ids=[row[0] for row in self.db.execute(f'SELECT edge_id FROM edge WHERE repository_id=? AND target_commit=? AND (from_node_id IN ({nm}) OR to_node_id IN ({nm}))',[event['repository_id'],event['target_commit'],*node_ids,*node_ids])]
   with self.db:
    self.db.execute(f"UPDATE node SET stale=1,stale_reason=? WHERE node_id IN ({nm})",[event['reason'],*node_ids])
    if edge_ids:
     em=','.join('?'*len(edge_ids)); self.db.execute(f"UPDATE edge SET stale=1,stale_reason=? WHERE edge_id IN ({em})",[event['reason'],*edge_ids])
    self.db.execute(f"UPDATE node_semantic SET stale=1,stale_reason=? WHERE repository_id=? AND target_commit=? AND node_id IN ({nm})",[event['reason'],event['repository_id'],event['target_commit'],*node_ids])
  mappings=[]
  for row in self.db.execute('SELECT mapping_id,nodes_json,edges_json FROM biz_mapping WHERE repository_id=? AND target_commit=?',(event['repository_id'],event['target_commit'])):
   mapping_nodes={item if isinstance(item,str) else item.get('node_id') for item in json.loads(row[1])}
   mapping_edges={item if isinstance(item,str) else item.get('edge_id') for item in json.loads(row[2])}
   if set(node_ids) & mapping_nodes or set(edge_ids) & mapping_edges: mappings.append(row[0])
  if mappings:
   with self.db:
    mm=','.join('?'*len(mappings)); self.db.execute(f"UPDATE biz_mapping SET status='stale',stale_reason=? WHERE mapping_id IN ({mm})",[event['reason'],*mappings])
  affected=node_ids+edge_ids+mappings
  with self.db:
   self.db.execute('UPDATE stale_event SET affected_objects_json=? WHERE event_id=?',(self.enc(affected),event['event_id']))
  return affected
 def stale_events(self,operation_id):
  return [self.dec(row) for row in self.db.execute('SELECT * FROM stale_event WHERE operation_id=? ORDER BY created_at,event_id',(operation_id,))]
 def create_evaluation_run(self, run):
  with self.db:
   self.db.execute('''INSERT INTO evaluation_run (evaluation_run_id,repository_id,target_commit,snapshot_id,tool_version,config_version,golden_set_version,status,metrics_json,threshold_results_json,report_uri,error_json) VALUES (?,?,?,?,?,?,?,?,?,?,?,?)''', (run['evaluation_run_id'],run['repository_id'],run['target_commit'],run['snapshot_id'],run['tool_version'],run['config_version'],run['golden_set_version'],run['status'],self.enc(run.get('metrics',{})),self.enc(run.get('threshold_results',{})),run.get('report_uri'),self.enc(run['error']) if run.get('error') is not None else None))
  return self.get_evaluation_run(run['evaluation_run_id'])
 def add_evaluation_sample_result(self, run_id, sample):
  with self.db:
   self.db.execute('''INSERT INTO evaluation_sample_result (evaluation_run_id,sample_id,status,latency_ms,token_cost,expected_json,actual_json,failure_json) VALUES (?,?,?,?,?,?,?,?) ON CONFLICT(evaluation_run_id,sample_id) DO UPDATE SET status=excluded.status,latency_ms=excluded.latency_ms,token_cost=excluded.token_cost,expected_json=excluded.expected_json,actual_json=excluded.actual_json,failure_json=excluded.failure_json''', (run_id,sample['sample_id'],sample.get('status','passed'),sample.get('latency_ms'),sample.get('token_cost'),self.enc(sample.get('expected_node_ids',[])),self.enc(sample.get('actual_node_ids',[])),self.enc(sample['failure']) if sample.get('failure') else None))
 def get_evaluation_run(self, run_id):
  row=self.db.execute('SELECT * FROM evaluation_run WHERE evaluation_run_id=?',(run_id,)).fetchone()
  if not row:return None
  result=self.dec(row); result['samples']=[self.dec(item) for item in self.db.execute('SELECT * FROM evaluation_sample_result WHERE evaluation_run_id=? ORDER BY sample_id',(run_id,))]
  return result
 def validate_manifest(self,manifest_id):
  from .validators import ValidationError
  manifest=self.artifact_manifest(manifest_id)
  if not manifest: raise ValidationError('manifest not found','not_found')
  run=self.analysis_run(manifest['run_id']); items=self.artifact_items(manifest_id)
  errors=[]
  if not run or any(manifest.get(k)!=run.get(k) for k in ('repository_id','target_commit','config_version')): errors.append({'code':'VERSION_MISMATCH'})
  if manifest['status'] != 'completed': errors.append({'code':'MANIFEST_INCOMPLETE'})
  for item in items:
   if item['status'] in {'pending','unresolved'} or item['status']=='failed' and not item.get('error'):
    errors.append({'code':'ARTIFACT_INCOMPLETE','artifact_id':item['artifact_id'],'object_id':item['object_id']})
   if item['source_revision'] != manifest['target_commit']:
    errors.append({'code':'VERSION_MISMATCH','artifact_id':item['artifact_id']})
  return {'valid':not errors,'errors':errors,'manifest':manifest,'items':items}
 def create_snapshot_catalog(self,snapshot):
  with self.db:
   self._insert('snapshot_catalog',snapshot,'snapshot_id')
  return self.snapshot_catalog(snapshot['snapshot_id'])
 def snapshot_catalog(self,snapshot_id):
  row=self.db.execute('SELECT * FROM snapshot_catalog WHERE snapshot_id=?',(snapshot_id,)).fetchone()
  return self.dec(row) if row else None
 def active_snapshot(self,repository_id):
  row=self.db.execute('SELECT * FROM active_snapshot WHERE repository_id=?',(repository_id,)).fetchone()
  return self.dec(row) if row else None
 def get_active_snapshot(self,repository_id):
  row=self.db.execute('SELECT a.repository_id,a.snapshot_id,a.version,s.status,s.target_commit,s.parent_snapshot_id FROM sync_active_snapshot a JOIN snapshot_catalog s ON s.snapshot_id=a.snapshot_id WHERE a.repository_id=?',(repository_id,)).fetchone()
  return self.dec(row) if row else self.active_snapshot(repository_id)
 def create_staging_snapshot(self,operation,gate,parent_snapshot_id=None):
  import uuid
  snapshot_id='snapshot-'+uuid.uuid4().hex
  with self.db:
   self._insert('snapshot_catalog',{'snapshot_id':snapshot_id,'manifest_id':gate.get('manifest_id',operation.get('manifest_id','')),'operation_id':operation['operation_id'],'repository_id':operation['repository_id'],'target_commit':operation['target_commit'],'status':'staging','parent_snapshot_id':parent_snapshot_id,'artifact_hash':gate.get('artifact_hash',''),'metadata':gate},'snapshot_id')
  return self.snapshot_catalog(snapshot_id)
 def restore_snapshot(self,repository_id,snapshot_id,expected_active_snapshot_id=None):
  return self.publish_snapshot(snapshot_id,repository_id,expected_active_snapshot_id)
 def resolve_published_snapshot(self, repository_id, target_commit=None, snapshot_id=None):
  from .errors import SnapshotNotPublishedError, VersionMismatchError
  selected_id = snapshot_id or ((self.active_snapshot(repository_id) or {}).get('snapshot_id'))
  snapshot = self.snapshot_catalog(selected_id) if selected_id else None
  if snapshot is None:
   # Preserve read compatibility for pre-catalog fixtures, but never select a different revision.
   has_rows = self.db.execute('''SELECT 1 FROM node WHERE repository_id=? AND target_commit=?
    UNION ALL SELECT 1 FROM evidence WHERE repository_id=? AND source_revision=?
    UNION ALL SELECT 1 FROM business_scope WHERE repository_id=? AND target_commit=?
    UNION ALL SELECT 1 FROM business_context WHERE repository_id=? AND target_commit=? LIMIT 1''', (repository_id, target_commit, repository_id, target_commit, repository_id, target_commit, repository_id, target_commit)).fetchone() if target_commit else None
   if has_rows and not self.db.execute('SELECT 1 FROM snapshot_catalog WHERE repository_id=? LIMIT 1', (repository_id,)).fetchone():
    snapshot = {'snapshot_id': f'legacy-{repository_id}-{target_commit}', 'repository_id': repository_id, 'target_commit': target_commit, 'status': 'published', 'config_version': None}
   else:
    raise SnapshotNotPublishedError(repository_id, target_commit, selected_id)
  if snapshot.get('status') != 'published':
   raise SnapshotNotPublishedError(repository_id, target_commit, snapshot.get('snapshot_id'))
  if snapshot.get('repository_id') != repository_id or (target_commit and snapshot.get('target_commit') != target_commit):
   raise VersionMismatchError(repository_id, target_commit, snapshot.get('snapshot_id'), snapshot.get('target_commit'))
  return snapshot
 def publish_snapshot(self,snapshot_id,repository_id,expected_parent_snapshot_id=None):
  from .errors import CASVersionMismatchError
  from .validators import ValidationError
  with self.db:
   snapshot=self.snapshot_catalog(snapshot_id)
   if not snapshot or snapshot['repository_id'] != repository_id:
    raise ValidationError('snapshot not found','not_found')
   gate=self.validate_manifest(snapshot['manifest_id'])
   if not gate['valid']:
    raise ValidationError('manifest validation failed','SYNC_GATE_BLOCKED',{'manifest':gate})
   current=self.active_snapshot(repository_id)
   current_id=current['snapshot_id'] if current else None
   if current_id != expected_parent_snapshot_id:
    raise CASVersionMismatchError(expected_parent_snapshot_id, current_id)
   version=(current['version'] + 1) if current else 1
   self.db.execute("UPDATE snapshot_catalog SET status='published',published_at=CURRENT_TIMESTAMP WHERE snapshot_id=?",(snapshot_id,))
   if current_id:
    self.db.execute("UPDATE snapshot_catalog SET status='superseded' WHERE snapshot_id=? AND status='published'",(current_id,))
   self.db.execute('''INSERT INTO active_snapshot(repository_id,snapshot_id,version) VALUES (?,?,?)
    ON CONFLICT(repository_id) DO UPDATE SET snapshot_id=excluded.snapshot_id,version=excluded.version,updated_at=CURRENT_TIMESTAMP''',(repository_id,snapshot_id,version))
   self.db.execute('''INSERT INTO sync_active_snapshot(repository_id,snapshot_id,version) VALUES (?,?,?)
    ON CONFLICT(repository_id) DO UPDATE SET snapshot_id=excluded.snapshot_id,version=excluded.version,updated_at=CURRENT_TIMESTAMP''',(repository_id,snapshot_id,version))
   return self.snapshot_catalog(snapshot_id) | {'version':version}
 def claim_idempotency(self, tool_name, repository_id, target_commit, client_key, payload_sha256, owner_id):
  key=(tool_name, repository_id, target_commit, client_key)
  self.db.execute('BEGIN IMMEDIATE')
  try:
   row=self.db.execute('SELECT * FROM idempotency_request WHERE tool_name=? AND repository_id=? AND target_commit=? AND client_key=?',key).fetchone()
   if row:
    if row['payload_sha256'] != payload_sha256:
     self.db.rollback(); return {'state':'conflict'}
    state=row['status']
    result=json.loads(row['result_json']) if row['result_json'] else None
    error=json.loads(row['error_json']) if row['error_json'] else None
    self.db.commit(); return {'state':state, 'result':result, 'error':error, 'owner_id':row['owner_id']}
   self.db.execute('INSERT INTO idempotency_request(tool_name,repository_id,target_commit,client_key,payload_sha256,result_json,status,owner_id,error_json) VALUES (?,?,?,?,?,\'{}\',\'running\',?,NULL)', (*key,payload_sha256,owner_id))
   self.db.commit(); return {'state':'owner', 'owner_id':owner_id}
  except Exception:
   self.db.rollback(); raise
 def complete_idempotency(self, tool_name, repository_id, target_commit, client_key, owner_id, result):
  with self.db:
   cur=self.db.execute('UPDATE idempotency_request SET status=\'succeeded\',result_json=?,updated_at=CURRENT_TIMESTAMP WHERE tool_name=? AND repository_id=? AND target_commit=? AND client_key=? AND status=\'running\' AND owner_id=?',(self.enc(result),tool_name,repository_id,target_commit,client_key,owner_id))
   if cur.rowcount != 1: raise RuntimeError('idempotency claim is no longer owned')
 def fail_idempotency(self, tool_name, repository_id, target_commit, client_key, owner_id, error):
  with self.db:
   cur=self.db.execute('UPDATE idempotency_request SET status=\'failed\',error_json=?,updated_at=CURRENT_TIMESTAMP WHERE tool_name=? AND repository_id=? AND target_commit=? AND client_key=? AND status=\'running\' AND owner_id=?',(self.enc(error),tool_name,repository_id,target_commit,client_key,owner_id))
   if cur.rowcount != 1: raise RuntimeError('idempotency claim is no longer owned')
 def nodes(self,c,ids=None,file_path=None):
  q='SELECT * FROM node WHERE repository_id=? AND target_commit=?'; a=[c['repository_id'],c['target_commit']]
  if ids:q+=f" AND node_id IN ({','.join('?'*len(ids))})"; a+=ids
  if file_path:q+=' AND file_path=?'; a.append(file_path)
  return [self.dec(r) for r in self.db.execute(q,a)]
 def search_nodes(self,c,terms,limit=20):
  rows=[self.dec(r) for r in self.db.execute('SELECT * FROM node WHERE repository_id=? AND target_commit=? ORDER BY node_id',(c['repository_id'],c['target_commit']))]
  matches=[]
  for row in rows:
   hay=' '.join(str(row.get(key,'')) for key in ('node_id','name','qualified_name','file_path')).lower()
   hit=[term for term in terms if term in hay]
   if hit:
    row['matched_terms']=hit; row['score']=len(set(hit)); matches.append(row)
  return sorted(matches,key=lambda item:(-item['score'],item['node_id']))[:limit]
 def edges(self,c,ids=None):
  q='SELECT * FROM edge WHERE repository_id=? AND target_commit=?'; a=[c['repository_id'],c['target_commit']]
  if ids:q+=f" AND edge_id IN ({','.join('?'*len(ids))})"; a+=ids
  return [self.dec(r) for r in self.db.execute(q,a)]
 def get_nodes(self,c,ids,file_path=None): return [NodeRecord.from_record(row) for row in self.nodes(c,ids,file_path)]
 def evidence(self,c,ids):
  q=f"SELECT * FROM evidence WHERE repository_id=? AND source_revision=? AND evidence_id IN ({','.join('?'*len(ids))})"; return [self.dec(r) for r in self.db.execute(q,[c['repository_id'],c['target_commit'],*ids])]
 def get_evidence(self,c,ids): return [EvidenceRecord.from_record(row) for row in self.evidence(c,ids)]
 def evidence_ids(self,c):
  return {row[0] for row in self.db.execute('SELECT evidence_id FROM evidence WHERE repository_id=? AND source_revision=?',(c['repository_id'],c['target_commit']))}
 def edge_ids(self,c):
  return {row[0] for row in self.db.execute('SELECT edge_id FROM edge WHERE repository_id=? AND target_commit=?',(c['repository_id'],c['target_commit']))}
 def edges(self,c,ids):
  if not ids: return []
  marks=','.join('?'*len(ids))
  return [self.dec(row) for row in self.db.execute(f'SELECT * FROM edge WHERE repository_id=? AND target_commit=? AND edge_id IN ({marks})',[c['repository_id'],c['target_commit'],*ids])]
 def query_edges(self,c,edge_ids=None,from_node_ids=None,to_node_ids=None,edge_types=None):
  clauses=['repository_id=?','target_commit=?']; args=[c['repository_id'],c['target_commit']]
  for values,column in ((edge_ids,'edge_id'),(from_node_ids,'from_node_id'),(to_node_ids,'to_node_id'),(edge_types,'edge_type')):
   if values:
    clauses.append(f"{column} IN ({','.join('?'*len(values))})"); args.extend(values)
  return [self.dec(row) for row in self.db.execute('SELECT * FROM edge WHERE '+' AND '.join(clauses)+' ORDER BY edge_id',args)]
 def business_directory(self,c):
  def rows(table):return [self.dec(row) for row in self.db.execute(f'SELECT * FROM {table} WHERE repository_id=? AND target_commit=?',(c['repository_id'],c['target_commit']))]
  return {'scopes':rows('business_scope'),'domains':rows('business_domain'),'concepts':rows('business_concept')}
 def get_business_directory(self,c):
  directory=self.business_directory(c)
  return BusinessDirectoryRecord(tuple(BusinessScopeRecord.from_record(row) for row in directory['scopes']),tuple(BusinessDomainRecord.from_record(row) for row in directory['domains']),tuple(BusinessConceptRecord.from_record(row) for row in directory['concepts']))
 def business_contexts(self,c):
  return [self.dec(row) for row in self.db.execute('SELECT * FROM business_context WHERE repository_id=? AND target_commit=?',(c['repository_id'],c['target_commit']))]
 def business_contexts_filtered(self,c,scope_id=None,domain_id=None,concept_id=None):
  query='SELECT bc.* FROM business_context bc JOIN business_concept co ON co.concept_id=bc.concept_id JOIN business_domain d ON d.domain_id=co.domain_id JOIN business_scope s ON s.scope_id=d.scope_id WHERE bc.repository_id=? AND bc.target_commit=?'; args=[c['repository_id'],c['target_commit']]
  for value,column in ((scope_id,'s.scope_id'),(domain_id,'d.domain_id'),(concept_id,'bc.concept_id')):
   if value: query+=f' AND {column}=?'; args.append(value)
  query+=' ORDER BY bc.context_id'
  return [self.dec(row) for row in self.db.execute(query,args)]
 def query_business_contexts(self,c,scope_id=None,domain_id=None,concept_id=None):
  return self.business_contexts_filtered(c,scope_id,domain_id,concept_id)
 def business_mappings(self,c,mapping_ids=None):
  query='SELECT * FROM biz_mapping WHERE repository_id=? AND target_commit=?'; args=[c['repository_id'],c['target_commit']]
  if mapping_ids:query+=f" AND mapping_id IN ({','.join('?'*len(mapping_ids))})";args+=mapping_ids
  mappings=[self.dec(row) for row in self.db.execute(query,args)]
  for mapping in mappings:
   mapping['steps']=[self.dec(row) for row in self.db.execute('SELECT * FROM biz_mapping_step WHERE mapping_id=? ORDER BY step_order',(mapping['mapping_id'],))]
   for step in mapping['steps']:step['order']=step.pop('step_order')
  return mappings
 def query_business_mappings(self,c,context_id,mapping_ids=None,document_type=None,statuses=("accepted",)):
  if not statuses: raise ValueError("statuses must not be empty")
  query='SELECT * FROM biz_mapping WHERE repository_id=? AND target_commit=? AND context_id=?'; args=[c['repository_id'],c['target_commit'],context_id]
  query += f" AND status IN ({','.join('?'*len(statuses))})"; args += list(statuses)
  if mapping_ids:
   query+=f" AND mapping_id IN ({','.join('?'*len(mapping_ids))})"; args+=mapping_ids
  if document_type:
   query+=' AND document_type=?'; args.append(document_type)
  query+=' ORDER BY context_id,mapping_id'
  mappings=[self.dec(row) for row in self.db.execute(query,args)]
  for mapping in mappings:
   mapping['steps']=[self.dec(row) for row in self.db.execute('SELECT * FROM biz_mapping_step WHERE mapping_id=? ORDER BY step_order',(mapping['mapping_id'],))]
   for step in mapping['steps']:step['order']=step.pop('step_order')
  return mappings
 def query_business_mappings_by_status(self,c,context_id=None,mapping_ids=None,statuses=None,accepted_only=False):
  clauses=['repository_id=?','target_commit=?']; args=[c['repository_id'],c['target_commit']]
  if context_id: clauses.append('context_id=?'); args.append(context_id)
  if mapping_ids: clauses.append(f"mapping_id IN ({','.join('?'*len(mapping_ids))})"); args.extend(mapping_ids)
  if accepted_only: statuses=('accepted',)
  if statuses:
   clauses.append(f"decision_status IN ({','.join('?'*len(statuses))})"); args.extend(statuses)
  rows=[self.dec(row) for row in self.db.execute('SELECT * FROM biz_mapping WHERE '+' AND '.join(clauses)+' ORDER BY mapping_id',args)]
  for mapping in rows:
   mapping['steps']=[self.dec(row) for row in self.db.execute('SELECT * FROM biz_mapping_step WHERE mapping_id=? ORDER BY step_order',(mapping['mapping_id'],))]
   for step in mapping['steps']: step['order']=step.pop('step_order')
  return rows
 def confirm_business_mapping(self,mapping_id,expected_version,status,actor,evidence_refs,reason):
  from .validators import ValidationError
  if status not in {'accepted','rejected','stale'}: raise ValidationError('invalid mapping decision status','VALIDATION_ERROR')
  if not actor or not evidence_refs: raise ValidationError('actor and evidence_refs are required','VALIDATION_ERROR')
  row=self.db.execute('SELECT * FROM biz_mapping WHERE mapping_id=?',(mapping_id,)).fetchone()
  if row is None: raise ValidationError('mapping not found','not_found')
  old=self.dec(row); current=old.get('decision_status') or old.get('status')
  allowed={'candidate':{'accepted','rejected'},'accepted':{'stale'},'rejected':set(),'stale':set()}
  if status not in allowed.get(current,set()): raise ValidationError('invalid mapping state transition','INVALID_STATE')
  with self.db:
   cur=self.db.execute('''UPDATE biz_mapping SET decision_status=?,status=?,version=version+1,confirmed_by=?,confirmed_at=CURRENT_TIMESTAMP,decision_reason=?,decision_evidence_refs_json=?,updated_at=CURRENT_TIMESTAMP
     WHERE mapping_id=? AND version=?''',(status,status,actor,reason,self.enc(evidence_refs),mapping_id,expected_version))
   if cur.rowcount != 1: raise ValidationError('mapping version conflict','CAS_CONFLICT',retryable=True)
  updated=self.dec(self.db.execute('SELECT * FROM biz_mapping WHERE mapping_id=?',(mapping_id,)).fetchone())
  return {'mapping_id':mapping_id,'old_version':expected_version,'new_version':updated['version'],'status':status,'cas':True}
 def business_context_exists_outside_context(self,c,context_id):
  row=self.db.execute('SELECT 1 FROM business_context WHERE repository_id=? AND context_id=? AND target_commit<>? LIMIT 1',(c['repository_id'],context_id,c['target_commit'])).fetchone()
  return row is not None
 def semantics(self,c,ids,include_stale=False):
  if not ids:return []
  active=" AND status='accepted' AND stale=0" if not include_stale else ""
  q=f"SELECT * FROM node_semantic WHERE repository_id=? AND target_commit=? AND node_id IN ({','.join('?'*len(ids))}){active}"; return [self.dec(r) for r in self.db.execute(q,[c['repository_id'],c['target_commit'],*ids])]
 def semantic_by_id(self,c,semantic_id):
  from .validators import ValidationError
  row=self.db.execute('SELECT * FROM node_semantic WHERE semantic_id=? AND repository_id=? AND target_commit=?',(semantic_id,c['repository_id'],c['target_commit'])).fetchone()
  if row is None: raise ValidationError('semantic not found','not_found')
  return self.dec(row)
 def confirm_semantic(self,c,semantic_id,confirmed_by,expected_version):
  from .validators import ValidationError
  with self.db:
   cursor=self.db.execute("UPDATE node_semantic SET status='accepted',confirmed_by=?,confirmed_at=CURRENT_TIMESTAMP,version=version+1 WHERE semantic_id=? AND repository_id=? AND target_commit=? AND status='candidate' AND stale=0 AND version=?",(confirmed_by,semantic_id,c['repository_id'],c['target_commit'],expected_version))
   if cursor.rowcount != 1: raise ValidationError('semantic version conflict','version_conflict',retryable=True)
   result=self.semantic_by_id(c,semantic_id)
   self.semantic_term_rebuild(c['repository_id'],c['target_commit'])
  return result
 def node_kind_map(self,c): return {r['node_id']:r['kind'] for r in self.db.execute('SELECT node_id,kind FROM node WHERE repository_id=? AND target_commit=?',(c['repository_id'],c['target_commit']))}
 def graph(self,c,seeds,direction='out',depth=1,edge_types=None,node_budget=100,edge_budget=200,stop_sub_kinds=None):
  seed_order=list(dict.fromkeys(seeds)); placeholders=','.join('?'*len(seed_order))
  start_rows=self.db.execute(f'SELECT * FROM node WHERE repository_id=? AND target_commit=? AND node_id IN ({placeholders})',[c['repository_id'],c['target_commit'],*seed_order]).fetchall()
  by_id={row['node_id']:self.dec(row) for row in start_rows}
  missing=[node_id for node_id in seed_order if node_id not in by_id]
  nodes=[]; node_depth={}; frontier=[]; stop_sub_kinds=set(stop_sub_kinds or ())
  for node_id in seed_order:
   if node_id in by_id:
    node=dict(by_id[node_id]); node['depth']=0; nodes.append(node); node_depth[node_id]=0; frontier.append(node_id)
  edges=[]; seen_edges=set(); truncated=False; reasons=[]
  if len(nodes)>node_budget:
   truncated=True; reasons.append('node_budget_exceeded')
  while frontier:
   current=frontier.pop(0); current_depth=node_depth[current]
   current_node=by_id.get(current) or next(item for item in nodes if item['node_id']==current)
   if current_node.get('sub_kind') in stop_sub_kinds:
    if 'stop_sub_kind_reached' not in reasons: reasons.append('stop_sub_kind_reached')
    continue
   if current_depth >= depth:
    # A frontier node at the configured depth may still have readable edges.
    # Report that boundary explicitly so callers can distinguish it from a leaf.
    if self.db.execute('SELECT 1 FROM edge WHERE repository_id=? AND target_commit=? AND (from_node_id=? OR to_node_id=?) LIMIT 1',(c['repository_id'],c['target_commit'],current,current)).fetchone():
     truncated=True
     if 'max_depth_reached' not in reasons: reasons.append('max_depth_reached')
    continue
   clauses=[]; args=[]
   if direction in ('out','both'): clauses.append('from_node_id=?'); args.append(current)
   if direction in ('in','both'): clauses.append('to_node_id=?'); args.append(current)
   rows=self.db.execute('SELECT * FROM edge WHERE repository_id=? AND target_commit=? AND ('+' OR '.join(clauses)+') ORDER BY edge_id',[c['repository_id'],c['target_commit'],*args]).fetchall()
   for row in rows:
    edge=self.dec(row)
    if edge_types and edge['edge_type'] not in edge_types: continue
    neighbor=edge['to_node_id'] if edge['from_node_id']==current else edge['from_node_id']
    if neighbor not in node_depth:
     neighbor_row=self.db.execute('SELECT * FROM node WHERE repository_id=? AND target_commit=? AND node_id=?',(c['repository_id'],c['target_commit'],neighbor)).fetchone()
     if neighbor_row is None: continue
     if len(nodes) >= node_budget:
      truncated=True
      if 'node_budget_exceeded' not in reasons: reasons.append('node_budget_exceeded')
      continue
     neighbor_node=self.dec(neighbor_row); neighbor_node['depth']=current_depth+1
     by_id[neighbor]=neighbor_node; node_depth[neighbor]=current_depth+1; nodes.append(neighbor_node); frontier.append(neighbor)
    if edge['edge_id'] in seen_edges: continue
    if len(edges) >= edge_budget:
     truncated=True
     if 'edge_budget_exceeded' not in reasons: reasons.append('edge_budget_exceeded')
     continue
    if edge['from_node_id'] not in node_depth or edge['to_node_id'] not in node_depth: continue
    seen_edges.add(edge['edge_id']); edges.append(edge)
  ordered_nodes=sorted(nodes,key=lambda item:(item['depth'],seed_order.index(item['node_id']) if item['node_id'] in seed_order else len(seed_order),item['node_id']))
  ordered_edges=sorted(edges,key=lambda item:(item['edge_id']))
  return {'nodes':ordered_nodes,'edges':ordered_edges,'entry_node_ids':[node_id for node_id in seed_order if node_id in node_depth],'missing_start_node_ids':missing,'truncated':truncated,'truncation_reasons':reasons,'truncation_reason':next((reason for reason in ('node_budget_exceeded','edge_budget_exceeded','stop_sub_kind_reached','max_depth_reached') if reason in reasons),None)}
