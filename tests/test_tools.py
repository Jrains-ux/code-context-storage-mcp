import json
from code_context_storage_mcp.tool_definitions import TOOL_DEFINITIONS, TOOL_CATALOG
from code_context_storage_mcp.server import handle
from code_context_storage_mcp.store import Store
from code_context_storage_mcp.contracts import TOOLS, CANONICAL_TOOLS

def facts():
 c={'repository_id':'r','target_commit':'c'}
 e={'evidence_id':'ev','repository_id':'r','evidence_type':'source_range','file_path':'C.java','start_line':1,'end_line':2,'source_revision':'c','extractor':'parser'}
 n={'node_id':'n','repository_id':'r','kind':'Behavior','sub_kind':'method','name':'m','qualified_name':'C#m','signature':'void m()','file_path':'C.java','start_line':1,'end_line':2,'language':'java','payload':{'declaring_type':'C','parameter_types':[],'return_type':'void'},'evidence_refs':['ev'],'target_commit':'c'}
 return c,e,n


def test_tool_catalog_preserves_all_mining_tools():
 assert set(TOOL_DEFINITIONS) == set(TOOLS) | set(CANONICAL_TOOLS)

def test_tools_are_narrow_and_schematized():
    assert len(TOOLS)==46
    assert all(TOOL_DEFINITIONS[x]['inputSchema']['type']=='object' and (TOOL_DEFINITIONS[x]['inputSchema']['required'] or x == 'skill_events') for x in TOOLS)


def test_business_tool_contract_is_registered():
 expected = {
  'business_candidates_validate', 'business_directory_batch_upsert',
  'business_contexts_batch_upsert', 'business_mappings_validate',
  'business_mappings_batch_upsert', 'business_coverage_record',
 }
 read_support = {'graph_context_get', 'node_batch_get', 'evidence_batch_get'}
 assert expected <= set(TOOLS)
 assert read_support <= set(TOOLS)
 assert all(TOOL_DEFINITIONS[name]['inputSchema']['type'] == 'object' for name in expected | read_support)

def test_canonical_query_and_decision_schemas_are_explicit():
 assert {"search_nodes", "get_edges", "find_paths", "analyze_impact", "traverse_graph"} <= set(TOOL_DEFINITIONS)
 assert set(TOOL_DEFINITIONS["search_nodes"]["inputSchema"]["required"]) == {"repository_id", "target_commit", "terms"}
 assert TOOL_DEFINITIONS["search_nodes"]["inputSchema"]["properties"]["terms"]["minItems"] == 1
 assert {"mapping_id", "expected_version", "status", "actor", "evidence_refs"} <= set(TOOL_DEFINITIONS["business_mapping_confirm"]["inputSchema"]["required"])

def test_tool_catalog_does_not_register_planned_capabilities():
 from code_context_storage_mcp.contracts import PLANNED_TOOLS
 assert not set(TOOL_DEFINITIONS) & PLANNED_TOOLS
 assert all(TOOL_CATALOG[name]["status"] == "planned" for name in PLANNED_TOOLS)

def test_commit_is_atomic_and_idempotent(tmp_path):
 s=Store(str(tmp_path/'db')); c,e,n=facts()
 out=handle(s,'code_facts_commit',{'context':c,'evidence':[e],'nodes':[n],'idempotency_key':'x'})
 assert out['committed'] and handle(s,'code_facts_commit',{'context':c,'evidence':[e],'nodes':[n],'idempotency_key':'x'})['idempotent_replay']
 assert len(s.nodes(c))==1

def test_invalid_payload_and_semantic_status_are_rejected(tmp_path):
 s=Store(str(tmp_path/'db')); c,e,n=facts()
 try: handle(s,'code_facts_validate',{'context':c,'evidence':[e],'nodes':[{**n,'payload':{}}]})
 except Exception as exc: assert 'payload missing' in str(exc)
 else: assert False
 handle(s,'code_facts_commit',{'context':c,'evidence':[e],'nodes':[n]})
 sem={'semantic_id':'s','node_id':'n','repository_id':'r','summary':'x','business_terms':[{'term':'x','normalized_term':'x','match_type':'exact','evidence_refs':['ev']}],'semantic_source':'ai_inferred','evidence_refs':['ev'],'status':'candidate','target_commit':'c'}
 out=handle(s,'node_semantic_batch_upsert',{'context':c,'semantics':[sem]})
 assert out['committed'] and out['fts']['indexed_semantics']==0
 assert s.search('r','x')==[]
 try: handle(s,'node_semantic_validate',{'context':c,'semantics':[{**sem,'status':'accepted'}]})
 except Exception: pass
 else: assert False
