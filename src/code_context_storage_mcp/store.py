import json, sqlite3, hashlib
from datetime import datetime, timezone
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
   script=migration.read_text(encoding='utf-8')
   if 'ALTER TABLE' not in script.upper():
    self.db.executescript(script)
    continue
   for statement in script.split(';'):
    statement=statement.strip()
    if not statement: continue
    if statement.upper().startswith('ALTER TABLE') and 'ADD COLUMN' in statement.upper():
     table=statement.split()[2]
     column=statement.upper().split('ADD COLUMN', 1)[1].strip().split()[0].lower()
     columns={row[1] for row in self.db.execute(f'PRAGMA table_info({table})')}
     if column in columns: continue
    try:
     self.db.execute(statement)
    except sqlite3.OperationalError as exc:
     if 'duplicate column name' not in str(exc).lower(): raise
  self.db.commit()
 def close(self): self.db.close()
 enc=staticmethod(lambda v: json.dumps(v,ensure_ascii=False,sort_keys=True))
 def dec(self,row):
  d=dict(row)
  for k,v in list(d.items()):
   if k.endswith('_json') and isinstance(v,str): d[k[:-5]]=json.loads(v); d.pop(k,None)
  return d
 def _snapshot_filter(self,c,column='snapshot_id'):
  snapshot_id=c.get('snapshot_id') if isinstance(c,dict) else None
  if not snapshot_id: return '', []
  exists=self.db.execute(f'SELECT 1 FROM {column if column in {"node","edge","evidence","node_semantic","business_scope","business_domain","business_concept","business_context","biz_mapping"} else "node"} WHERE snapshot_id=? LIMIT 1',(snapshot_id,)).fetchone() if column in {'node','edge','evidence','node_semantic','business_scope','business_domain','business_concept','business_context','biz_mapping'} else None
  return (' AND snapshot_id=?', [snapshot_id]) if exists else ('', [])
 def _insert(self,table,r,key):
  aliases={'payload':'payload_json','evidence_refs':'evidence_refs_json','tags':'tags_json','call_sites':'call_sites_json','semantics':'semantics_json','business_terms':'business_terms_json','aliases':'aliases_json','entry_rules':'entry_rules_json','preconditions':'preconditions_json','trigger':'trigger_json','state_changes':'state_changes_json','data_changes':'data_changes_json','side_effects':'side_effects_json','related_mappings':'related_mappings_json','nodes':'nodes_json','edges':'edges_json','source_read_refs':'source_read_refs_json','trigger_node_ids':'trigger_node_ids_json','report':'report_json','depends_on':'depends_on_json','node_ids':'node_ids_json','edge_ids':'edge_ids_json','scope':'scope_json','changes':'changes_json','metadata':'metadata_json','error':'error_json'}
  r={aliases.get(k,k):v for k,v in r.items()}
  allowed={x[1] for x in self.db.execute(f'PRAGMA table_info({table})')}; r={k:v for k,v in r.items() if k in allowed}
  for k in list(r):
   if k.endswith('_json') and not isinstance(r[k],str): r[k]=self.enc(r[k])
  keys=(key,) if isinstance(key,str) else tuple(key); cols=list(r); marks=','.join('?'*len(cols)); updates=','.join(f'{c}=excluded.{c}' for c in cols if c not in keys)
  colsql=','.join(cols)
  self.db.execute(f"INSERT INTO {table} ({colsql}) VALUES ({marks}) ON CONFLICT({','.join(keys)}) DO UPDATE SET {updates}",[r[c] for c in cols]); return r[key] if isinstance(key,str) else tuple(r[item] for item in key)
 def _write_snapshot(self,snapshot_id):
  from .validators import ValidationError
  if not snapshot_id: return None
  snapshot=self.snapshot_catalog(snapshot_id)
  if not snapshot: raise ValidationError('snapshot not found','SNAPSHOT_NOT_FOUND')
  if snapshot['status']!='staging': raise ValidationError('writes require staging snapshot','SYNC_GATE_BLOCKED')
  return snapshot
 def atomic_facts(self,nodes,evidence,snapshot_id=None):
  self._write_snapshot(snapshot_id)
  nodes=[{**item,'snapshot_id':snapshot_id} if snapshot_id else item for item in nodes]
  evidence=[{**item,'snapshot_id':snapshot_id} if snapshot_id else item for item in evidence]
  with self.db:
   for e in evidence:self._insert('evidence',e,'evidence_id')
   for n in nodes:self._insert('node',n,'node_id')
 def save_code_facts(self,nodes,evidence,snapshot_id=None): self.atomic_facts([item.to_record() for item in nodes],[item.to_record() for item in evidence],snapshot_id)
 def save_evidence(self,evidence):
  with self.db:self._insert('evidence',evidence.to_record(),'evidence_id')
 def save_node(self,node):
  with self.db:self._insert('node',node.to_record(),'node_id')
 def atomic_edges(self,edges,snapshot_id=None):
  self._write_snapshot(snapshot_id)
  edges=[{**item,'snapshot_id':snapshot_id} if snapshot_id else item for item in edges]
  with self.db:
   for e in edges:self._insert('edge',e,'edge_id')
 def save_edges(self,edges,snapshot_id=None): self.atomic_edges([item.to_record() for item in edges],snapshot_id)
 def save_edge(self,edge): self.save_edges((edge,))
 def atomic_semantics(self,ss,snapshot_id=None):
  self._write_snapshot(snapshot_id)
  ss=[{**item,'snapshot_id':snapshot_id} if snapshot_id else item for item in ss]
  with self.db:
   for s in ss:self._insert('node_semantic',s,'semantic_id')
 def save_semantics(self,semantics,snapshot_id=None): self.atomic_semantics([item.to_record() for item in semantics],snapshot_id)
 def save_semantic(self,semantic): self.save_semantics((semantic,))
 def atomic_business_directory(self,directory,snapshot_id=None):
  self._write_snapshot(snapshot_id)
  directory={key:[{**item,'snapshot_id':snapshot_id} if snapshot_id else item for item in values] for key,values in directory.items()}
  with self.db:
   for record in directory['scopes']:self._insert('business_scope',record,'scope_id')
   for record in directory['domains']:self._insert('business_domain',record,'domain_id')
   for record in directory['concepts']:self._insert('business_concept',record,'concept_id')
 def save_business_directory(self,scopes,domains,concepts,snapshot_id=None): self.atomic_business_directory({'scopes':[item.to_record() for item in scopes],'domains':[item.to_record() for item in domains],'concepts':[item.to_record() for item in concepts]},snapshot_id)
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
 def rebuild_business_fts(self, c):
  import re, unicodedata
  def tokens(value):
   text=unicodedata.normalize('NFKC', str(value or '')).casefold()
   words=re.findall(r'[a-z0-9_]+|[\u4e00-\u9fff]', text)
   return {item for item in words if item}
  rows=[]
  directory=self.business_directory(c)
  for kind, key, fields in (('scope','scope_id',('name','display_name','summary')),('domain','domain_id',('name','display_name','summary')),('concept','concept_id',('name','display_name','normalized_name','summary','concept')),('context','context_id',('name','summary'))):
   source={'scope':directory['scopes'],'domain':directory['domains'],'concept':directory['concepts'],'context':self.business_contexts(c)}[kind]
   for item in source:
    aliases=item.get('aliases',[])
    values=[item.get(field,'') for field in fields]+list(aliases)
    for token in set().union(*(tokens(value) for value in values)):
     rows.append((c['repository_id'],c['target_commit'],c.get('snapshot_id'),kind,item[key],token,0.0,item.get('status','active'),self.enc(aliases)))
  for mapping in self.business_mappings(c):
   values=[mapping.get('title'),mapping.get('requirement'),mapping.get('summary')]
   for token in set().union(*(tokens(value) for value in values)):
    rows.append((c['repository_id'],c['target_commit'],c.get('snapshot_id'),'mapping',mapping['mapping_id'],token,0.0,mapping.get('decision_status') or mapping.get('status','candidate'),'[]'))
  with self.db:
   self.db.execute('DELETE FROM business_fts WHERE repository_id=? AND target_commit=? AND (snapshot_id=? OR snapshot_id IS NULL)',(c['repository_id'],c['target_commit'],c.get('snapshot_id')))
   self.db.executemany('INSERT OR REPLACE INTO business_fts(repository_id,target_commit,snapshot_id,entity_type,entity_id,normalized_token,rank,status,aliases_json) VALUES (?,?,?,?,?,?,?,?,?)',rows)
  return {'indexed_entries':len(rows),'repository_id':c['repository_id'],'target_commit':c['target_commit'],'snapshot_id':c.get('snapshot_id')}
 def search_business_fts(self,c,query,entity_types=None,statuses=None,limit=20,offset=0,match='AND'):
  import re, unicodedata
  text=unicodedata.normalize('NFKC',str(query or '')).casefold()
  terms=re.findall(r'[a-z0-9_]+|[\u4e00-\u9fff]',text)
  if not terms:return {'items':[],'total':0,'truncated':False,'terms':[]}
  clauses=['repository_id=?','target_commit=?']; args=[c['repository_id'],c['target_commit']]
  if statuses is None: clauses.append('status=?'); args.append('accepted')
  if c.get('snapshot_id'): clauses.append('(snapshot_id=? OR snapshot_id IS NULL)'); args.append(c['snapshot_id'])
  if entity_types: clauses.append('entity_type IN ('+','.join('?'*len(entity_types))+')'); args.extend(entity_types)
  if statuses: clauses.append('status IN ('+','.join('?'*len(statuses))+')'); args.extend(statuses)
  rows=[self.dec(row) for row in self.db.execute('SELECT * FROM business_fts WHERE '+' AND '.join(clauses)+' ORDER BY entity_type,entity_id,normalized_token',args)]
  grouped={}
  for row in rows: grouped.setdefault((row['entity_type'],row['entity_id']),set()).add(row['normalized_token'])
  selected=[{'entity_type':kind,'entity_id':eid,'matched_terms':sorted(set(terms)&matched)} for (kind,eid),matched in grouped.items() if (all(any(term in token for token in matched) for term in terms) if match.upper()=='AND' else any(any(term in token for token in matched) for term in terms))]
  selected.sort(key=lambda item:(item['entity_type'],item['entity_id']))
  total=len(selected); page=selected[offset:offset+limit]
  return {'items':page,'total':total,'offset':offset,'limit':limit,'truncated':offset+len(page)<total,'terms':terms,'match':match.upper()}
 def record_business_coverage(self,coverage):
  with self.db:self._insert('business_coverage',coverage,'coverage_id')
  return coverage['coverage_id']
 def save_business_coverage(self,coverage): return self.record_business_coverage(coverage.to_record())
 def upsert(self,table,record):
  return self._insert(table,record,{'node':'node_id','edge':'edge_id','evidence':'evidence_id','node_semantic':'semantic_id'}[table])
 def rebuild_fts(self,repository_id,target_commit,include_statuses=None):
  return self.semantic_term_rebuild(repository_id, target_commit, include_statuses=include_statuses)
 def semantic_term_rebuild(self,repository_id,target_commit,snapshot_id=None,include_statuses=None):
  statuses=tuple(include_statuses or ('accepted',))
  if not statuses: raise ValueError('include_statuses must not be empty')
  placeholders=','.join('?'*len(statuses))
  with self.db:
   scope='repository_id=? AND target_commit=? AND (snapshot_id IS ? OR snapshot_id IS NULL)'; scope_args=(repository_id,target_commit,snapshot_id)
   before=self.db.execute('SELECT COUNT(*) FROM semantic_term_index WHERE '+scope,scope_args).fetchone()[0]
   self.db.execute('DELETE FROM semantic_term_index WHERE '+scope,scope_args)
   rows=self.db.execute(f'''SELECT s.business_terms_json,s.node_id,s.semantic_id,s.status,s.semantic_source
     FROM node_semantic s JOIN node n ON n.node_id=s.node_id
     WHERE s.repository_id=? AND s.target_commit=? AND (s.snapshot_id IS ? OR s.snapshot_id IS NULL) AND (n.snapshot_id IS ? OR n.snapshot_id IS NULL) AND s.status IN ({placeholders}) AND s.stale=0 AND n.stale=0''',(repository_id,target_commit,snapshot_id,snapshot_id,*statuses))
   entries=[]
   for row in rows:
    for term in json.loads(row[0]):
     normalized=(term.get('normalized_term') or term.get('term') or '').strip().lower()
     if not normalized: continue
     entries.append((repository_id,target_commit,snapshot_id,normalized,term.get('concept_id'),row[1],row[2],row[3],row[4]))
   self.db.executemany('INSERT OR IGNORE INTO semantic_term_index (repository_id,target_commit,snapshot_id,normalized_term,concept_id,node_id,semantic_id,semantic_status,semantic_source) VALUES (?,?,?,?,?,?,?,?,?)',entries)
   after=self.db.execute('SELECT COUNT(*) FROM semantic_term_index WHERE '+scope,scope_args).fetchone()[0]
  pairs=[{'snapshot_id':entry[2],'semantic_id':entry[6],'normalized_term':entry[3]} for entry in entries]
  return {'snapshot_id':snapshot_id,'indexed_semantics':len({entry[6] for entry in entries}),'indexed_terms':len({entry[3] for entry in entries}),'indexed_entries':after,'removed_entries':max(0,before-after),'pairs':pairs}
 def semantic_term_search(self,repository_id,target_commit,term,limit=20,snapshot_id=None):
  if snapshot_id is None:
   active=self.active_snapshot(repository_id)
   snapshot_id=active.get('snapshot_id') if active else None
  rows=self.db.execute("SELECT normalized_term,concept_id,node_id,semantic_id,semantic_status,semantic_source,snapshot_id FROM semantic_term_index WHERE repository_id=? AND target_commit=? AND (snapshot_id IS ? OR snapshot_id IS NULL) AND semantic_status='accepted' AND normalized_term LIKE ? ORDER BY rowid LIMIT ?",(repository_id,target_commit,snapshot_id,'%'+term+'%',limit))
  return [dict(row) for row in rows]
 def semantic_terms(self,c,terms,concept_id=None,node_ids=None,statuses=None,limit=20):
  import unicodedata
  terms=[unicodedata.normalize('NFKC',term).strip().casefold() for term in terms if isinstance(term,str) and term.strip()]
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
     WHERE s.repository_id=? AND s.target_commit=? AND (s.snapshot_id IS ? OR s.snapshot_id IS NULL) AND (n.snapshot_id IS ? OR n.snapshot_id IS NULL) AND s.status IN (''' + status_marks + ''') AND s.stale=0 AND n.stale=0'''
   for row in self.db.execute(query,[c['repository_id'],c['target_commit'],c.get('snapshot_id'),c.get('snapshot_id'),*statuses]):
    for entry in json.loads(row[0]):
     normalized=unicodedata.normalize('NFKC', (entry.get('normalized_term') or entry.get('term') or '')).strip().casefold()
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
   self.db.execute('INSERT INTO idempotency_request(tool_name,repository_id,target_commit,client_key,payload_sha256,result_json) VALUES (?,?,?,?,?,?) ON CONFLICT(tool_name,repository_id,target_commit,client_key) DO NOTHING',(tool_name,repository_id,target_commit,client_key,payload_sha256,self.enc(result)))
  saved=self.get_idempotency(tool_name,repository_id,target_commit,client_key)
  if saved and saved['payload_sha256'] != payload_sha256:
   from .validators import ValidationError
   raise ValidationError('idempotency payload conflict','IDEMPOTENCY_CONFLICT')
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
  if not operation or operation['repository_id'] != c['repository_id']: return None
  if 'target_commit' in c and operation['target_commit'] != c['target_commit']: return None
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
 def save_checkpoint(self,run_id,checkpoint):
  from .validators import ValidationError
  required=('checkpoint_id','manifest_id','source_snapshot_id','target_staging_snapshot_id','completed_phase','completed_object_ids','reference_matrix_digest','payload_digest','lease_owner','lease_expires_at','created_at')
  if any(key not in checkpoint for key in required):
   raise ValidationError('checkpoint is incomplete','CHECKPOINT_NOT_RESUMABLE',{'missing':[key for key in required if key not in checkpoint]})
  run=self.analysis_run(run_id)
  if not run: raise ValidationError('analysis run not found','JOB_NOT_FOUND')
  with self.db:
   changed=self.db.execute('''UPDATE analysis_run SET checkpoint_id=?,checkpoint_json=?,lease_owner=?,lease_expires_at=?,status=?,phase=?,updated_at=CURRENT_TIMESTAMP WHERE run_id=?''',
    (checkpoint['checkpoint_id'],self.enc(checkpoint),checkpoint['lease_owner'],checkpoint['lease_expires_at'],'failed' if run['status']=='failed' else 'pending','checkpointed',run_id)).rowcount
   if changed != 1: raise ValidationError('checkpoint was not persisted','CHECKPOINT_NOT_RESUMABLE')
  return self.analysis_run(run_id)
 def load_checkpoint(self,run_id):
  run=self.analysis_run(run_id)
  return (run or {}).get('checkpoint')
 def acquire_lease(self,run_id,owner_id,now,expires_at):
  with self.db:
   changed=self.db.execute('''UPDATE analysis_run SET lease_owner=?,lease_expires_at=?,updated_at=CURRENT_TIMESTAMP
    WHERE run_id=? AND (lease_owner IS NULL OR lease_expires_at IS NULL OR lease_expires_at<=? OR lease_owner=?)''',
    (owner_id,expires_at,run_id,now,owner_id)).rowcount
  return changed == 1
 def renew_lease(self,run_id,owner_id,now,expires_at):
  with self.db:
   changed=self.db.execute('''UPDATE analysis_run SET lease_expires_at=?,updated_at=CURRENT_TIMESTAMP
    WHERE run_id=? AND lease_owner=? AND lease_expires_at>?''',(expires_at,run_id,owner_id,now)).rowcount
  return changed == 1
 def release_lease(self,run_id,owner_id):
  with self.db:
   changed=self.db.execute('UPDATE analysis_run SET lease_owner=NULL,lease_expires_at=NULL,updated_at=CURRENT_TIMESTAMP WHERE run_id=? AND lease_owner=?',(run_id,owner_id)).rowcount
  if changed != 1:
   from .validators import ValidationError
   raise ValidationError('lease owner mismatch','CHECKPOINT_NOT_RESUMABLE')
 def cancel_run(self,run_id,actor='system'):
  from .validators import ValidationError
  run=self.analysis_run(run_id)
  if not run: raise ValidationError('analysis run not found','JOB_NOT_FOUND')
  if run['status'] in {'completed','cancelled'}:
   raise ValidationError('job is not cancellable','JOB_NOT_CANCELLABLE',retryable=False)
  if run['status'] == 'failed' and not run.get('checkpoint'):
   raise ValidationError('job is not cancellable','JOB_NOT_CANCELLABLE',retryable=False)
  with self.db:
   changed=self.db.execute('''UPDATE analysis_run SET status='cancelled',phase='cancelled',error_json=?,lease_owner=NULL,lease_expires_at=NULL,completed_at=CURRENT_TIMESTAMP,updated_at=CURRENT_TIMESTAMP WHERE run_id=? AND status IN ('pending','running','failed')''',(self.enc({'code':'CANCELLED','actor':actor}),run_id)).rowcount
   if changed != 1: raise ValidationError('job is not cancellable','JOB_NOT_CANCELLABLE')
  return self.analysis_run(run_id)
 def resume_run(self,run_id,resume_operation_id,owner_id,checkpoint,now=None):
  from .validators import ValidationError
  run=self.analysis_run(run_id)
  now=now or datetime.now(timezone.utc).isoformat()
  current=self.load_checkpoint(run_id)
  if not run or run['status'] not in {'failed','pending'} or not current or not checkpoint or any(current.get(key)!=checkpoint.get(key) for key in ('checkpoint_id','manifest_id','source_snapshot_id','target_staging_snapshot_id','reference_matrix_digest','payload_digest')):
   raise ValidationError('checkpoint cannot be resumed','CHECKPOINT_NOT_RESUMABLE',{'commit_guarantee':'none'})
  if current.get('lease_expires_at') and current['lease_expires_at'] <= now:
   if not self.acquire_lease(run_id,owner_id,now,checkpoint['lease_expires_at']):
    raise ValidationError('checkpoint lease cannot be acquired','CHECKPOINT_NOT_RESUMABLE',{'commit_guarantee':'none'})
  elif current.get('lease_owner') and current.get('lease_owner') != owner_id:
   raise ValidationError('checkpoint lease is owned by another worker','CHECKPOINT_NOT_RESUMABLE',{'commit_guarantee':'none','lease_owner':current.get('lease_owner')})
  with self.db:
   changed=self.db.execute('''UPDATE analysis_run SET status='running',phase='resuming',resume_of_operation_id=?,lease_owner=?,lease_expires_at=?,updated_at=CURRENT_TIMESTAMP WHERE run_id=? AND status IN ('failed','pending')''',(run['operation_id'],owner_id,checkpoint['lease_expires_at'],run_id)).rowcount
   if changed != 1: raise ValidationError('checkpoint cannot be resumed','CHECKPOINT_NOT_RESUMABLE',{'commit_guarantee':'none'})
  result=self.analysis_run(run_id)
  result['resume_of']=run['operation_id']
  return result
 def find_stale_analysis_runs(self, heartbeat_seconds=300):
  return [self.dec(row) for row in self.db.execute("SELECT * FROM analysis_run WHERE status='running' AND updated_at < datetime('now', ?)",(f'-{int(heartbeat_seconds)} seconds',))]
 def recover_analysis_run(self,run_id):
  from .validators import ValidationError
  run=self.analysis_run(run_id)
  if not run: raise ValidationError('analysis run not found','SNAPSHOT_NOT_FOUND')
  if run['status']!='failed': raise ValidationError('analysis run is not recoverable','INVALID_STATE')
  if not run.get('checkpoint_id'): raise ValidationError('recovery requires checkpoint','RECOVERY_CONFIRMATION_REQUIRED')
  return self.update_analysis_run(run_id,'running','recovered',run.get('progress',{}))
 def create_artifact_manifest(self,manifest,items=None):
  items=items or []
  from .validators import ValidationError, validate_artifact_item
  run=self.analysis_run(manifest['run_id'])
  if not run: raise ValidationError('analysis run not found','SNAPSHOT_NOT_FOUND')
  if any(manifest.get(k) != run.get(k) for k in ('repository_id','target_commit','config_version')):
   raise ValidationError('manifest version context mismatch','MANIFEST_INVALID')
  for item in items: validate_artifact_item(item,run['target_commit'])
  existing=self.artifact_manifest(manifest['manifest_id'])
  if existing:
   immutable=('repository_id','target_commit','config_version','parser_version','manifest_hash')
   if existing.get('status') not in {'staging'} and any(existing.get(k) != manifest.get(k) for k in immutable if manifest.get(k) is not None):
    raise ValidationError('manifest is immutable','MANIFEST_INVALID')
   if existing.get('status') == 'staging' and manifest.get('status') in {'completed','validated','rejected'}:
    with self.db:
     self.db.execute('''UPDATE artifact_manifest SET scope_json=?,config_version=?,parser_version=?,artifact_counts_json=?,coverage_json=?,validation_errors_json=?,status=?,manifest_hash=?,truncation_json=? WHERE manifest_id=?''',
      (self.enc(manifest.get('scope',existing.get('scope',{}))),manifest.get('config_version',existing['config_version']),manifest.get('parser_version',existing.get('parser_version','unknown')),self.enc(manifest.get('artifact_counts',existing.get('artifact_counts',{}))),self.enc(manifest.get('coverage',existing.get('coverage',{}))),self.enc(manifest.get('validation_errors',existing.get('validation_errors',[]))),manifest['status'],manifest.get('manifest_hash',existing.get('manifest_hash','')),self.enc(manifest.get('truncation',existing.get('truncation',{}))),manifest['manifest_id']))
    existing=self.artifact_manifest(manifest['manifest_id'])
   return existing
  with self.db:
   self.db.execute('''INSERT INTO artifact_manifest
     (manifest_id,run_id,repository_id,target_commit,scope_json,config_version,parser_version,artifact_counts_json,coverage_json,validation_errors_json,status,manifest_hash,truncation_json)
     VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)''',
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
  immutable={**event}
  immutable.setdefault('affected_objects', [])
  immutable.setdefault('changed_paths', [p for p in (event.get('file_path'), event.get('previous_file_path')) if p])
  immutable.setdefault('replacement_refs', [])
  immutable.setdefault('dependency_type', 'file_change')
  immutable.setdefault('event_version', 1)
  canonical={k:immutable.get(k) for k in ('event_id','operation_id','repository_id','baseline_commit','target_commit','source_snapshot_id','target_snapshot_id','object_type','object_id','change_kind','file_path','previous_file_path','reason','dependency_type','changed_paths','affected_objects','replacement_refs','event_version')}
  canonical_json=json.dumps(canonical,ensure_ascii=False,sort_keys=True,separators=(',',':'))
  immutable['fingerprint']=hashlib.sha256(canonical_json.encode()).hexdigest()
  immutable.setdefault('resolved_at', None)
  immutable.setdefault('dismissed', 0)
  immutable.setdefault('status', 'active')
  with self.db:
   self.db.execute('''INSERT INTO stale_event(event_id,operation_id,repository_id,baseline_commit,target_commit,change_kind,file_path,previous_file_path,reason,affected_objects_json,source_snapshot_id,target_snapshot_id,dependency_type,changed_paths_json,replacement_refs_json,event_version,fingerprint,object_type,object_id,resolved_at,dismissed,status)
    VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?) ON CONFLICT(event_id) DO NOTHING''',
    (immutable['event_id'],immutable['operation_id'],immutable['repository_id'],immutable['baseline_commit'],immutable['target_commit'],immutable['change_kind'],immutable['file_path'],immutable.get('previous_file_path'),immutable['reason'],self.enc(immutable['affected_objects']),immutable.get('source_snapshot_id'),immutable.get('target_snapshot_id'),immutable['dependency_type'],self.enc(immutable['changed_paths']),self.enc(immutable['replacement_refs']),immutable['event_version'],immutable['fingerprint'],immutable.get('object_type'),immutable.get('object_id'),immutable['resolved_at'],immutable['dismissed'],immutable['status']))
  return self.stale_event_projection(immutable['event_id'])

 def stale_event_projection(self,event_id):
  row=self.db.execute('SELECT * FROM stale_event WHERE event_id=?',(event_id,)).fetchone()
  if not row:return None
  result=self.dec(row)
  result['changed_paths']=result.pop('changed_paths',json.loads(result.pop('changed_paths_json','[]') or '[]'))
  result['replacement_refs']=result.pop('replacement_refs',json.loads(result.pop('replacement_refs_json','[]') or '[]'))
  result['affected_objects']=result.pop('affected_objects',json.loads(result.pop('affected_objects_json','[]') or '[]'))
  return result

 def validate_reference_matrix(self,matrix):
  required={'node','edge','node_semantic','semantic_fts','biz_mapping','business_fts'}
  from .validators import ValidationError
  if set(matrix or {}) != required:
   raise ValidationError('reference matrix is incomplete','ARTIFACT_CONFLICT',{'reason':'REFERENCE_MATRIX_INVALID','commit_guarantee':'none'})
  for key,value in matrix.items():
   if not isinstance(value,dict) or not isinstance(value.get('affected',value.get('affected_terms')),list):
    raise ValidationError('reference matrix is invalid','ARTIFACT_CONFLICT',{'reason':'REFERENCE_MATRIX_INVALID','commit_guarantee':'none'})
  return True

 def propagate_stale_atomic(self,event,matrix):
  from .validators import ValidationError
  self.validate_reference_matrix(matrix)
  affected=matrix['node']['affected']+matrix['edge']['affected']+matrix['node_semantic']['affected']+matrix['biz_mapping']['affected']
  expected=set(event.get('affected_objects',[]))
  if not set(affected) <= expected:
   raise ValidationError('reference matrix does not close affected objects','ARTIFACT_CONFLICT',{'reason':'REFERENCE_MATRIX_INVALID','commit_guarantee':'none'})
  try:
   with self.db:
    source_snapshot=event.get('source_snapshot_id')
    target_snapshot=event.get('target_snapshot_id')
    semantic_ids=matrix['node_semantic']['affected']
    # Materialize the current source index into the staging snapshot before the
    # source rows are transitioned to candidate/stale.  This is an index
    # projection only; source object rows are intentionally not rewritten here.
    if semantic_ids and source_snapshot and target_snapshot:
     self.semantic_term_rebuild(event['repository_id'], event['baseline_commit'], snapshot_id=source_snapshot)
     marks=','.join('?'*len(semantic_ids))
     source_pairs=self.db.execute(
      f'''SELECT repository_id,target_commit,normalized_term,concept_id,node_id,semantic_id,
                 semantic_status,semantic_source
          FROM semantic_term_index
          WHERE repository_id=? AND snapshot_id=? AND semantic_id IN ({marks})''',
      [event['repository_id'],source_snapshot,*semantic_ids]).fetchall()
     self.db.executemany(
      '''INSERT OR IGNORE INTO semantic_term_index
         (repository_id,target_commit,snapshot_id,normalized_term,concept_id,node_id,semantic_id,semantic_status,semantic_source)
         VALUES (?,?,?,?,?,?,?,?,?)''',
      [(row['repository_id'],event['target_commit'],target_snapshot,row['normalized_term'],row['concept_id'],row['node_id'],row['semantic_id'],row['semantic_status'],row['semantic_source']) for row in source_pairs])
    else:
     source_pairs=[]
    self.create_stale_event(event)
    def mark(table,column,ids,updates):
     if not ids:return
     marks=','.join('?'*len(ids)); self.db.execute(f'UPDATE {table} SET {updates} WHERE {column} IN ({marks})',[*ids])
    if matrix['node']['stale']: self.db.execute(f"UPDATE node SET stale=1,stale_reason=? WHERE node_id IN ({','.join('?'*len(matrix['node']['stale']))})",[event['reason'],*matrix['node']['stale']])
    if matrix['edge']['stale']: self.db.execute(f"UPDATE edge SET stale=1,stale_reason=? WHERE edge_id IN ({','.join('?'*len(matrix['edge']['stale']))})",[event['reason'],*matrix['edge']['stale']])
    if matrix['node_semantic']['stale']: self.db.execute(f"UPDATE node_semantic SET stale=1,stale_reason=?,status='candidate' WHERE semantic_id IN ({','.join('?'*len(matrix['node_semantic']['stale']))})",[event['reason'],*matrix['node_semantic']['stale']])
    if matrix['biz_mapping']['stale']: self.db.execute(f"UPDATE biz_mapping SET status='candidate',decision_status='candidate',stale_reason=? WHERE mapping_id IN ({','.join('?'*len(matrix['biz_mapping']['stale']))})",[event['reason'],*matrix['biz_mapping']['stale']])
    self.db.execute('DELETE FROM business_fts WHERE entity_type=? AND entity_id IN (%s)' % ','.join('?'*len(matrix['biz_mapping']['affected'])), ['mapping',*matrix['biz_mapping']['affected']]) if matrix['biz_mapping']['affected'] else None
   semantic_pairs=[{'snapshot_id':target_snapshot,'semantic_id':row['semantic_id'],'normalized_term':row['normalized_term']} for row in source_pairs]
   return {'reference_matrix':matrix,'event_id':event['event_id'],'target_staging_snapshot_id':target_snapshot,'active_snapshot_unchanged':True,'derived_index_results':{'semantic_fts':{'snapshot_id':target_snapshot,'removed_entries':len(source_pairs),'indexed_entries':len(semantic_pairs),'indexed_semantics':len({item['semantic_id'] for item in semantic_pairs}),'indexed_terms':len({item['normalized_term'] for item in semantic_pairs}),'pairs':semantic_pairs},'business_fts':'rebuilt'}}
  except ValidationError: raise
  except sqlite3.Error as exc:
   raise ValidationError(str(exc),'ARTIFACT_CONFLICT',{'reason':'REFERENCE_MATRIX_INVALID','commit_guarantee':'none'})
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
  return [self.stale_event_projection(row['event_id']) for row in self.db.execute('SELECT event_id FROM stale_event WHERE operation_id=? ORDER BY created_at,event_id',(operation_id,))]
 def record_stale_event(self,event):
  from .validators import ValidationError
  snapshot_id=event.get('snapshot_id')
  if not snapshot_id:
   try: snapshot_id=self.resolve_write_snapshot(event['operation_id'])['snapshot_id']
   except ValidationError: raise ValidationError('stale event requires snapshot','SNAPSHOT_NOT_FOUND')
  row=self.db.execute('SELECT * FROM stale_events WHERE event_id=?',(event['event_id'],)).fetchone()
  if row: return self.dec(row)
  with self.db:
   self.db.execute('''INSERT INTO stale_events(event_id,operation_id,snapshot_id,object_type,object_id,change_kind,reason,replacement_refs_json)
    VALUES (?,?,?,?,?,?,?,?)''',(event['event_id'],event['operation_id'],snapshot_id,event.get('object_type','unknown'),event.get('object_id',event.get('file_path','')),event['change_kind'],event['reason'],self.enc(event.get('replacement_refs',[]))))
  return self.dec(self.db.execute('SELECT * FROM stale_events WHERE event_id=?',(event['event_id'],)).fetchone())
 def confirm_recovery(self,subject_type,subject_id,expected_version,snapshot_id,evidence_refs,actor=None,reason=''):
  from .validators import ValidationError
  if not actor or not evidence_refs: raise ValidationError('recovery confirmation requires actor and evidence','RECOVERY_CONFIRMATION_REQUIRED')
  table={'node':'node','edge':'edge','semantic':'node_semantic','mapping':'biz_mapping'}.get(subject_type)
  if not table: raise ValidationError('unsupported recovery subject','VALIDATION_ERROR')
  key={'node':'node_id','edge':'edge_id','semantic':'semantic_id','mapping':'mapping_id'}[subject_type]
  row=self.db.execute(f'SELECT * FROM {table} WHERE {key}=? AND snapshot_id=?',(subject_id,snapshot_id)).fetchone()
  if not row: raise ValidationError('recovery subject not found','SNAPSHOT_NOT_FOUND')
  current=dict(row); version=current.get('version',1)
  if version!=expected_version: raise ValidationError('recovery version mismatch','CAS_VERSION_MISMATCH')
  new_version=version+1
  with self.db:
   self.db.execute(f"UPDATE {table} SET stale=0,stale_reason=NULL,version=? WHERE {key}=? AND snapshot_id=? AND version=?",(new_version,subject_id,snapshot_id,expected_version))
   self.db.execute('''INSERT INTO confirmation_audit(audit_id,subject_type,subject_id,decision,expected_version,result_version,evidence_refs_json,reason,snapshot_id) VALUES (?,?,?,?,?,?,?,?,?)''',('audit-'+subject_id+'-'+str(new_version),subject_type,subject_id,'accepted',expected_version,new_version,self.enc(evidence_refs),reason,snapshot_id))
  return {'subject_id':subject_id,'status':'accepted','version':new_version,'snapshot_id':snapshot_id}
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
 def validate_manifest(self,manifest_id,snapshot_id=None):
  from .validators import ValidationError
  manifest=self.artifact_manifest(manifest_id)
  if not manifest: raise ValidationError('manifest not found','MANIFEST_NOT_FOUND')
  if snapshot_id and (not self.snapshot_catalog(snapshot_id) or self.snapshot_catalog(snapshot_id).get('manifest_id') != manifest_id):
   raise ValidationError('manifest does not belong to snapshot','MANIFEST_INVALID')
  run=self.analysis_run(manifest['run_id']); items=self.artifact_items(manifest_id)
  errors=[]
  if not run or any(manifest.get(k)!=run.get(k) for k in ('repository_id','target_commit','config_version')): errors.append({'code':'VERSION_MISMATCH'})
  if manifest['status'] != 'completed': errors.append({'code':'MANIFEST_INCOMPLETE'})
  if manifest['status'] == 'completed' and not items: errors.append({'code':'ARTIFACT_INCOMPLETE'})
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
 def list_snapshot_catalog(self, repository_id, target_commit=None, status=None, limit=50, offset=0):
  clauses=['repository_id=?']; args=[repository_id]
  if target_commit:
   clauses.append('target_commit=?'); args.append(target_commit)
  if status and status != 'all':
   clauses.append('status=?'); args.append(status)
  total=self.db.execute('SELECT COUNT(*) FROM snapshot_catalog WHERE '+' AND '.join(clauses), args).fetchone()[0]
  rows=[self.dec(row) for row in self.db.execute('SELECT * FROM snapshot_catalog WHERE '+' AND '.join(clauses)+' ORDER BY created_at DESC,snapshot_id DESC LIMIT ? OFFSET ?', [*args,limit,offset])]
  active=self.active_snapshot(repository_id)
  active_id=active.get('snapshot_id') if active else None
  for row in rows:
   row['active']=row['snapshot_id']==active_id
   row['source_revision']=row.get('target_commit')
   row['config_version']=(row.get('metadata') or {}).get('config_version')
   metadata=row.get('metadata') or {}
   row['quality_summary']=metadata.get('quality_summary', metadata.get('coverage', {}))
  return {'items':rows,'total':total,'offset':offset,'limit':limit,'truncated':offset+len(rows)<total,
          'next_page_token':str(offset+limit) if offset+len(rows)<total else None,'active_snapshot_id':active_id}
 def active_snapshot(self,repository_id):
  row=self.db.execute('SELECT * FROM active_snapshot WHERE repository_id=?',(repository_id,)).fetchone()
  return self.dec(row) if row else None
 def get_active_snapshot(self,repository_id):
  row=self.db.execute('SELECT a.repository_id,a.snapshot_id,a.version,s.status,s.target_commit,s.parent_snapshot_id FROM sync_active_snapshot a JOIN snapshot_catalog s ON s.snapshot_id=a.snapshot_id WHERE a.repository_id=?',(repository_id,)).fetchone()
  return self.dec(row) if row else self.active_snapshot(repository_id)
 def create_staging_snapshot(self,operation,gate,parent_snapshot_id=None):
  import uuid
  manifest_id=gate.get('manifest_id',operation.get('manifest_id','manifest-'+operation['operation_id']))
  snapshot_id='snapshot-'+uuid.uuid4().hex
  with self.db:
   self._insert('snapshot_catalog',{'snapshot_id':snapshot_id,'manifest_id':manifest_id,'operation_id':operation['operation_id'],'repository_id':operation['repository_id'],'target_commit':operation['target_commit'],'status':'staging','parent_snapshot_id':parent_snapshot_id,'artifact_hash':gate.get('artifact_hash',''),'metadata':gate},'snapshot_id')
  return self.snapshot_catalog(snapshot_id)
 def resolve_read_snapshot(self,repository_id,snapshot_id=None):
  from .validators import ValidationError
  selected=self.snapshot_catalog(snapshot_id) if snapshot_id else None
  if snapshot_id and not selected: raise ValidationError('snapshot not found','SNAPSHOT_NOT_FOUND')
  if not selected:
   pointer=self.db.execute('SELECT active_snapshot_id AS snapshot_id FROM repository_active_snapshot WHERE repository_id=?',(repository_id,)).fetchone()
   selected=self.snapshot_catalog(pointer['snapshot_id']) if pointer else None
  if not selected: selected=self.active_snapshot(repository_id) and self.snapshot_catalog(self.active_snapshot(repository_id)['snapshot_id'])
  if not selected: raise ValidationError('snapshot not found','SNAPSHOT_NOT_FOUND')
  if selected['repository_id']!=repository_id: raise ValidationError('snapshot repository mismatch','SNAPSHOT_NOT_FOUND')
  if selected['status']!='published': raise ValidationError('snapshot is not published','SNAPSHOT_NOT_PUBLISHED')
  return {'repository_id':repository_id,'snapshot_id':selected['snapshot_id'],'target_commit':selected['target_commit']}
 def resolve_write_snapshot(self,operation_id):
  from .validators import ValidationError
  row=self.db.execute("SELECT * FROM snapshot_catalog WHERE operation_id=? AND status='staging' ORDER BY created_at DESC LIMIT 1",(operation_id,)).fetchone()
  if not row: raise ValidationError('staging snapshot not found','SNAPSHOT_NOT_FOUND')
  return self.dec(row)
 def publish_snapshot_cas(self,operation_id,snapshot_id,manifest_id,expected_parent_snapshot_id=None):
  from .validators import ValidationError
  operation=self.sync_operation(operation_id); snapshot=self.snapshot_catalog(snapshot_id)
  if not snapshot or not self.artifact_manifest(manifest_id): raise ValidationError('manifest not found','MANIFEST_NOT_FOUND')
  if not operation or snapshot['operation_id']!=operation_id or snapshot['manifest_id']!=manifest_id: raise ValidationError('publish context conflict','PUBLISH_CONFLICT')
  if snapshot['status']!='staging': raise ValidationError('snapshot is not staging','PUBLISH_CONFLICT')
  gate=self.validate_manifest(manifest_id,snapshot_id)
  if not gate['valid']: raise ValidationError('manifest validation failed','MANIFEST_INVALID',gate)
  run=self.analysis_run_for_operation(operation_id)
  if not run or run['status']!='completed': raise ValidationError('analysis run is not completed','SYNC_GATE_BLOCKED')
  with self.db:
   current=self.db.execute('SELECT * FROM repository_active_snapshot WHERE repository_id=?',(snapshot['repository_id'],)).fetchone()
   current_id=current['active_snapshot_id'] if current else None; version=current['version'] if current else 0
   if current_id!=expected_parent_snapshot_id: raise ValidationError('active snapshot changed','CAS_VERSION_MISMATCH')
   self.db.execute("UPDATE snapshot_catalog SET status='published',published_at=CURRENT_TIMESTAMP WHERE snapshot_id=?",(snapshot_id,))
   if current_id:self.db.execute("UPDATE snapshot_catalog SET status='superseded' WHERE snapshot_id=? AND status='published'",(current_id,))
   new_version=version+1
   self.db.execute('''INSERT INTO repository_active_snapshot(repository_id,active_snapshot_id,version) VALUES (?,?,?)
    ON CONFLICT(repository_id) DO UPDATE SET active_snapshot_id=excluded.active_snapshot_id,version=excluded.version,updated_at=CURRENT_TIMESTAMP''',(snapshot['repository_id'],snapshot_id,new_version))
   self.db.execute('''INSERT INTO active_snapshot(repository_id,snapshot_id,version) VALUES (?,?,?) ON CONFLICT(repository_id) DO UPDATE SET snapshot_id=excluded.snapshot_id,version=excluded.version,updated_at=CURRENT_TIMESTAMP''',(snapshot['repository_id'],snapshot_id,new_version))
   self.db.execute('''INSERT INTO sync_active_snapshot(repository_id,snapshot_id,version) VALUES (?,?,?) ON CONFLICT(repository_id) DO UPDATE SET snapshot_id=excluded.snapshot_id,version=excluded.version,updated_at=CURRENT_TIMESTAMP''',(snapshot['repository_id'],snapshot_id,new_version))
   return self.snapshot_catalog(snapshot_id)|{'version':new_version,'parent_snapshot_id':current_id}
 def restore_snapshot(self,repository_id,snapshot_id,expected_active_snapshot_id=None):
  return self.publish_snapshot(snapshot_id,repository_id,expected_active_snapshot_id)
 def resolve_published_snapshot(self, repository_id, target_commit=None, snapshot_id=None):
  from .errors import SnapshotNotPublishedError, SnapshotStaleError, VersionMismatchError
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
  if snapshot.get('status') == 'superseded':
   raise SnapshotStaleError(repository_id, target_commit, snapshot.get('snapshot_id'))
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
  q='SELECT * FROM node WHERE repository_id=? AND target_commit=?'; a=[c['repository_id'],c['target_commit']]; sf,sa=self._snapshot_filter(c,'node'); q+=sf; a+=sa
  if ids:q+=f" AND node_id IN ({','.join('?'*len(ids))})"; a+=ids
  if file_path:q+=' AND file_path=?'; a.append(file_path)
  rows=[self.dec(r) for r in self.db.execute(q,a)]
  if c.get('snapshot_id'):
   active=(self.active_snapshot(c['repository_id']) or {}).get('snapshot_id')
   for row in rows: row['old_evidence_trace_only']=row.get('snapshot_id') != active
  return rows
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
  q='SELECT * FROM edge WHERE repository_id=? AND target_commit=?'; a=[c['repository_id'],c['target_commit']]; sf,sa=self._snapshot_filter(c,'edge'); q+=sf; a+=sa
  if ids:q+=f" AND edge_id IN ({','.join('?'*len(ids))})"; a+=ids
  return [self.dec(r) for r in self.db.execute(q,a)]
 def get_nodes(self,c,ids,file_path=None): return [NodeRecord.from_record(row) for row in self.nodes(c,ids,file_path)]
 def evidence(self,c,ids):
  sf,sa=self._snapshot_filter(c,'evidence'); q=f"SELECT * FROM evidence WHERE repository_id=? AND source_revision=?{sf} AND evidence_id IN ({','.join('?'*len(ids))})"; return [self.dec(r) for r in self.db.execute(q,[c['repository_id'],c['target_commit'],*sa,*ids])]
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
  def rows(table):
   query=f'SELECT * FROM {table} WHERE repository_id=? AND target_commit=?'; args=[c['repository_id'],c['target_commit']]
   if c.get('snapshot_id'):
    query+=' AND (snapshot_id=? OR snapshot_id IS NULL)'; args.append(c['snapshot_id'])
   return [self.dec(row) for row in self.db.execute(query,args)]
  return {'scopes':rows('business_scope'),'domains':rows('business_domain'),'concepts':rows('business_concept')}
 def get_business_directory(self,c):
  directory=self.business_directory(c)
  return BusinessDirectoryRecord(tuple(BusinessScopeRecord.from_record(row) for row in directory['scopes']),tuple(BusinessDomainRecord.from_record(row) for row in directory['domains']),tuple(BusinessConceptRecord.from_record(row) for row in directory['concepts']))
 def business_contexts(self,c):
  query='SELECT * FROM business_context WHERE repository_id=? AND target_commit=?'; args=[c['repository_id'],c['target_commit']]
  if c.get('snapshot_id'): query+=' AND (snapshot_id=? OR snapshot_id IS NULL)'; args.append(c['snapshot_id'])
  return [self.dec(row) for row in self.db.execute(query,args)]
 def business_contexts_filtered(self,c,scope_id=None,domain_id=None,concept_id=None):
  query='SELECT bc.* FROM business_context bc JOIN business_concept co ON co.concept_id=bc.concept_id JOIN business_domain d ON d.domain_id=co.domain_id JOIN business_scope s ON s.scope_id=d.scope_id WHERE bc.repository_id=? AND bc.target_commit=?'; args=[c['repository_id'],c['target_commit']]
  if c.get('snapshot_id'): query+=' AND (bc.snapshot_id=? OR bc.snapshot_id IS NULL)'; args.append(c['snapshot_id'])
  for value,column in ((scope_id,'s.scope_id'),(domain_id,'d.domain_id'),(concept_id,'bc.concept_id')):
   if value: query+=f' AND {column}=?'; args.append(value)
  query+=' ORDER BY bc.context_id'
  return [self.dec(row) for row in self.db.execute(query,args)]
 def query_business_contexts(self,c,scope_id=None,domain_id=None,concept_id=None):
  return self.business_contexts_filtered(c,scope_id,domain_id,concept_id)
 def business_mappings(self,c,mapping_ids=None):
  query='SELECT * FROM biz_mapping WHERE repository_id=? AND target_commit=?'; args=[c['repository_id'],c['target_commit']]
  if c.get('snapshot_id'): query+=' AND (snapshot_id=? OR snapshot_id IS NULL)'; args.append(c['snapshot_id'])
  if mapping_ids:query+=f" AND mapping_id IN ({','.join('?'*len(mapping_ids))})";args+=mapping_ids
  mappings=[self.dec(row) for row in self.db.execute(query,args)]
  for mapping in mappings:
   mapping['steps']=[self.dec(row) for row in self.db.execute('SELECT * FROM biz_mapping_step WHERE mapping_id=? ORDER BY step_order',(mapping['mapping_id'],))]
   for step in mapping['steps']:step['order']=step.pop('step_order')
  return mappings
 def query_business_mappings(self,c,context_id,mapping_ids=None,document_type=None,statuses=("accepted",)):
  if not statuses: raise ValueError("statuses must not be empty")
  query='SELECT * FROM biz_mapping WHERE repository_id=? AND target_commit=? AND context_id=?'; args=[c['repository_id'],c['target_commit'],context_id]
  if c.get('snapshot_id'): query+=' AND (snapshot_id=? OR snapshot_id IS NULL)'; args.append(c['snapshot_id'])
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
  if c.get('snapshot_id'): clauses.append('(snapshot_id=? OR snapshot_id IS NULL)'); args.append(c['snapshot_id'])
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
 def confirm_business_mapping(self,mapping_id,expected_version,status,actor,evidence_refs,reason,context=None):
  from .validators import ValidationError
  if status not in {'accepted','rejected','stale'}: raise ValidationError('invalid mapping decision status','VALIDATION_ERROR')
  if not actor or not evidence_refs: raise ValidationError('actor and evidence_refs are required','VALIDATION_ERROR')
  query='SELECT * FROM biz_mapping WHERE mapping_id=?'; args=[mapping_id]
  if context:
   query+=' AND repository_id=? AND target_commit=?'; args.extend([context.get('repository_id'),context.get('target_commit')])
   if context.get('snapshot_id'): query+=' AND (snapshot_id=? OR snapshot_id IS NULL)'; args.append(context['snapshot_id'])
  row=self.db.execute(query,args).fetchone()
  if row is None: raise ValidationError('mapping not found','not_found')
  old=self.dec(row); current=old.get('decision_status') or old.get('status')
  allowed={'candidate':{'accepted','rejected'},'accepted':{'stale'},'rejected':set(),'stale':set()}
  if status not in allowed.get(current,set()): raise ValidationError('invalid mapping state transition','INVALID_STATE')
  with self.db:
   cur=self.db.execute('''UPDATE biz_mapping SET decision_status=?,status=?,version=version+1,confirmed_by=?,confirmed_at=CURRENT_TIMESTAMP,decision_reason=?,decision_evidence_refs_json=?,updated_at=CURRENT_TIMESTAMP
     WHERE mapping_id=? AND version=?''',(status,status,actor,reason,self.enc(evidence_refs),mapping_id,expected_version))
   if cur.rowcount != 1: raise ValidationError('mapping version conflict','CAS_CONFLICT',retryable=True)
  updated=self.dec(self.db.execute('SELECT * FROM biz_mapping WHERE mapping_id=?',(mapping_id,)).fetchone())
  with self.db:
   self.db.execute('''INSERT OR IGNORE INTO confirmation_audit(audit_id,subject_type,subject_id,decision,expected_version,result_version,evidence_refs_json,reason,snapshot_id) VALUES (?,?,?,?,?,?,?,?,?)''',('mapping-'+mapping_id+'-'+str(updated['version']),'business_mapping',mapping_id,status,expected_version,updated['version'],self.enc(evidence_refs),reason or '',updated.get('snapshot_id') or (context or {}).get('snapshot_id') or 'legacy'))
  return {'mapping_id':mapping_id,'old_version':expected_version,'new_version':updated['version'],'status':status,'cas':True}
 def confirmation_audit(self, subject_id=None, snapshot_id=None, subject_type='business_mapping'):
  query='SELECT * FROM confirmation_audit WHERE subject_type=?'; args=[subject_type]
  if subject_id: query+=' AND subject_id=?'; args.append(subject_id)
  if snapshot_id: query+=' AND snapshot_id=?'; args.append(snapshot_id)
  return [self.dec(row) for row in self.db.execute(query+' ORDER BY created_at,audit_id',args)]
 def business_context_exists_outside_context(self,c,context_id):
  row=self.db.execute('SELECT 1 FROM business_context WHERE repository_id=? AND context_id=? AND target_commit<>? LIMIT 1',(c['repository_id'],context_id,c['target_commit'])).fetchone()
  return row is not None
 def semantics(self,c,ids,include_stale=False):
  if not ids:return []
  active=" AND status='accepted' AND stale=0" if not include_stale else ""
  sf,sa=self._snapshot_filter(c,'node_semantic'); q=f"SELECT * FROM node_semantic WHERE repository_id=? AND target_commit=?{sf} AND node_id IN ({','.join('?'*len(ids))}){active}"
  results=[self.dec(r) for r in self.db.execute(q,[c['repository_id'],c['target_commit'],*sa,*ids])]
  for result in results: result['stale']=bool(result['stale'])
  return results
 def semantic_by_id(self,c,semantic_id):
  from .validators import ValidationError
  row=self.db.execute('SELECT * FROM node_semantic WHERE semantic_id=? AND repository_id=? AND target_commit=?',(semantic_id,c['repository_id'],c['target_commit'])).fetchone()
  if row is None: raise ValidationError('semantic not found','not_found')
  result=self.dec(row)
  result['stale']=bool(result['stale'])
  return result
 def confirm_semantic(self,c,semantic_id,confirmed_by,expected_version):
  from .validators import ValidationError
  with self.db:
   cursor=self.db.execute("UPDATE node_semantic SET status='accepted',confirmed_by=?,confirmed_at=CURRENT_TIMESTAMP,version=version+1 WHERE semantic_id=? AND repository_id=? AND target_commit=? AND status='candidate' AND stale=0 AND version=?",(confirmed_by,semantic_id,c['repository_id'],c['target_commit'],expected_version))
   if cursor.rowcount != 1: raise ValidationError('semantic version conflict','version_conflict',retryable=True)
   result=self.semantic_by_id(c,semantic_id)
   self.semantic_term_rebuild(c['repository_id'],c['target_commit'],snapshot_id=c.get('snapshot_id'))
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
