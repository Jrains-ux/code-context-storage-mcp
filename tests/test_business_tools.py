import pytest
from code_context_storage_mcp.server import handle
from code_context_storage_mcp.store import Store
from code_context_storage_mcp.validators import ValidationError


def payload():
    context={"repository_id":"r","target_commit":"c"}
    evidence={"evidence_id":"ev","repository_id":"r","evidence_type":"source","source_revision":"c","extractor":"test"}
    node={"node_id":"n","repository_id":"r","kind":"Behavior","sub_kind":"method","name":"run","qualified_name":"A#run","signature":"void run()","file_path":"A.java","start_line":1,"end_line":2,"language":"java","payload":{"declaring_type":"A","parameter_types":[],"return_type":"void"},"evidence_refs":["ev"],"target_commit":"c"}
    edge={"edge_id":"e","repository_id":"r","from_node_id":"n","to_node_id":"n","edge_type":"calls","call_sites":[{"file_path":"A.java","start_line":1,"end_line":1}],"semantics":{"summary":"calls","interaction_role":"call","impact":"continues"},"evidence_level":"ai_inferred","is_heuristic":True,"evidence_refs":["ev"],"status":"active","stale":False,"target_commit":"c"}
    common={"repository_id":"r","target_commit":"c","status":"candidate","source":"ai_inferred","evidence_refs":["ev"]}
    directory={"scopes":[{**common,"scope_id":"s","name":"S","summary":"S"}],"domains":[{**common,"domain_id":"d","scope_id":"s","name":"D","summary":"D"}],"concepts":[{**common,"concept_id":"p","domain_id":"d","name":"P","normalized_name":"p","summary":"P"}]}
    contexts=[{**common,"context_id":"x","concept_id":"p","name":"X","summary":"X","trigger_node_ids":["n"]}]
    mapping={**common,"mapping_id":"m","biz_id":"b","scope_id":"s","domain_id":"d","concept_id":"p","context_id":"x","document_type":"flow","title":"T","requirement":"R","summary":"M","preconditions":[],"trigger":{},"steps":[{"step_id":"step","order":1,"step_type":"action","summary":"Run","node_ids":["n"],"edge_ids":["e"],"depends_on":[],"evidence_refs":["ev"],"source_read_refs":["investigation-1"]}],"state_changes":[],"data_changes":[],"side_effects":[],"nodes":[{"node_id":"n","step_ids":["step"]}],"edges":[{"edge_id":"e","step_ids":["step"]}],"confidence":0.8,"confirmed_by":None,"created_at":"2026-08-22T00:00:00Z","updated_at":"2026-08-22T00:00:00Z","stale_reason":None}
    coverage={"coverage_id":"coverage-1","run_id":"run-1","repository_id":"r","target_commit":"c","report":{},"status":"completed","recorded_at":"2026-08-22T00:00:00Z"}
    return context,evidence,node,edge,directory,contexts,mapping,coverage


def test_business_mapping_validation_requires_source_reads_and_is_idempotent(tmp_path):
    store=Store(str(tmp_path/'db.sqlite'));context,evidence,node,edge,directory,contexts,mapping,coverage=payload()
    handle(store,'code_facts_commit',{'context':context,'nodes':[node],'evidence':[evidence]})
    handle(store,'edge_batch_upsert',{'context':context,'edges':[edge]})
    handle(store,'business_directory_batch_upsert',{'context':context,**directory})
    handle(store,'business_contexts_batch_upsert',{'context':context,'contexts':contexts})
    mapping['steps'][0]['source_read_refs']=[]
    with pytest.raises(ValidationError,match='source_read_refs'): handle(store,'business_mappings_validate',{'context':context,'mappings':[mapping]})
    mapping['steps'][0]['source_read_refs']=['investigation-1']
    assert handle(store,'business_mappings_validate',{'context':context,'mappings':[mapping]})['valid']
    out=handle(store,'business_mappings_batch_upsert',{'context':context,'mappings':[mapping],'idempotency_key':'mapping'})
    assert out['committed']
    assert handle(store,'business_mappings_batch_upsert',{'context':context,'mappings':[mapping],'idempotency_key':'mapping'})['idempotent_replay']
    assert handle(store,'business_coverage_record',{'context':context,'coverage':coverage})['status']=='recorded'
