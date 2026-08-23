CREATE TABLE IF NOT EXISTS business_scope (
  scope_id TEXT PRIMARY KEY, repository_id TEXT NOT NULL, target_commit TEXT NOT NULL,
  name TEXT NOT NULL, display_name TEXT NOT NULL DEFAULT '', description TEXT NOT NULL DEFAULT '', summary TEXT NOT NULL, evidence_refs_json TEXT NOT NULL,
  status TEXT NOT NULL, source TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS business_domain (
  domain_id TEXT PRIMARY KEY, scope_id TEXT NOT NULL REFERENCES business_scope(scope_id),
  repository_id TEXT NOT NULL, target_commit TEXT NOT NULL, name TEXT NOT NULL,
  display_name TEXT NOT NULL DEFAULT '', description TEXT NOT NULL DEFAULT '',
  summary TEXT NOT NULL, evidence_refs_json TEXT NOT NULL, status TEXT NOT NULL, source TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS business_concept (
  concept_id TEXT PRIMARY KEY, domain_id TEXT NOT NULL REFERENCES business_domain(domain_id),
  repository_id TEXT NOT NULL, target_commit TEXT NOT NULL, name TEXT NOT NULL,
  concept TEXT NOT NULL DEFAULT '', display_name TEXT NOT NULL DEFAULT '', type TEXT NOT NULL DEFAULT 'flow',
  aliases_json TEXT NOT NULL DEFAULT '[]', entry_rules_json TEXT NOT NULL DEFAULT '[]',
  normalized_name TEXT NOT NULL, summary TEXT NOT NULL, evidence_refs_json TEXT NOT NULL,
  status TEXT NOT NULL, source TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS business_context (
  context_id TEXT PRIMARY KEY, concept_id TEXT NOT NULL REFERENCES business_concept(concept_id),
  repository_id TEXT NOT NULL, target_commit TEXT NOT NULL, name TEXT NOT NULL,
  summary TEXT NOT NULL, trigger_node_ids_json TEXT NOT NULL, evidence_refs_json TEXT NOT NULL,
  status TEXT NOT NULL, source TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS biz_mapping (
  mapping_id TEXT PRIMARY KEY, biz_id TEXT NOT NULL,
  scope_id TEXT NOT NULL REFERENCES business_scope(scope_id),
  domain_id TEXT NOT NULL REFERENCES business_domain(domain_id),
  concept_id TEXT NOT NULL REFERENCES business_concept(concept_id),
  context_id TEXT NOT NULL REFERENCES business_context(context_id),
  repository_id TEXT NOT NULL, target_commit TEXT NOT NULL, document_type TEXT NOT NULL,
  title TEXT NOT NULL, requirement TEXT NOT NULL, summary TEXT NOT NULL,
  preconditions_json TEXT NOT NULL, trigger_json TEXT NOT NULL, state_changes_json TEXT NOT NULL,
  data_changes_json TEXT NOT NULL, side_effects_json TEXT NOT NULL, nodes_json TEXT NOT NULL,
  edges_json TEXT NOT NULL, evidence_refs_json TEXT NOT NULL, status TEXT NOT NULL,
  source TEXT NOT NULL, confidence REAL, confirmed_by TEXT, created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL, stale_reason TEXT
);
CREATE TABLE IF NOT EXISTS biz_mapping_step (
  mapping_id TEXT NOT NULL REFERENCES biz_mapping(mapping_id) ON DELETE CASCADE,
  step_id TEXT NOT NULL, step_order INTEGER NOT NULL, step_type TEXT NOT NULL,
  summary TEXT NOT NULL, node_ids_json TEXT NOT NULL, edge_ids_json TEXT NOT NULL,
  depends_on_json TEXT NOT NULL, evidence_refs_json TEXT NOT NULL, source_read_refs_json TEXT NOT NULL,
  preconditions_json TEXT NOT NULL DEFAULT '[]', state_changes_json TEXT NOT NULL DEFAULT '[]',
  data_changes_json TEXT NOT NULL DEFAULT '[]', side_effects_json TEXT NOT NULL DEFAULT '[]',
  related_mappings_json TEXT NOT NULL DEFAULT '[]',
  PRIMARY KEY(mapping_id, step_id), UNIQUE(mapping_id, step_order)
);
CREATE TABLE IF NOT EXISTS business_coverage (
  coverage_id TEXT PRIMARY KEY, run_id TEXT NOT NULL, repository_id TEXT NOT NULL,
  target_commit TEXT NOT NULL, report_json TEXT NOT NULL, status TEXT NOT NULL, recorded_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS biz_mapping_context_idx ON biz_mapping(context_id, repository_id, target_commit);
CREATE INDEX IF NOT EXISTS biz_mapping_step_mapping_idx ON biz_mapping_step(mapping_id, step_order);
