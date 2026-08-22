PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS node (
  node_id TEXT PRIMARY KEY, repository_id TEXT NOT NULL, kind TEXT NOT NULL,
  sub_kind TEXT, name TEXT NOT NULL, qualified_name TEXT NOT NULL,
  signature TEXT, file_path TEXT NOT NULL, start_line INTEGER NOT NULL,
  end_line INTEGER NOT NULL, language TEXT NOT NULL, payload_json TEXT NOT NULL,
  evidence_refs_json TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'active',
  stale INTEGER NOT NULL DEFAULT 0, stale_reason TEXT,
  target_commit TEXT NOT NULL, UNIQUE(repository_id, target_commit, qualified_name)
);
CREATE TABLE IF NOT EXISTS edge (
  edge_id TEXT PRIMARY KEY, repository_id TEXT NOT NULL, from_node_id TEXT NOT NULL,
  to_node_id TEXT NOT NULL, edge_type TEXT NOT NULL, relation_key TEXT,
  tags_json TEXT NOT NULL DEFAULT '[]', call_sites_json TEXT NOT NULL DEFAULT '[]',
  semantics_json TEXT NOT NULL, evidence_level TEXT NOT NULL,
  confidence REAL, is_heuristic INTEGER NOT NULL, evidence_refs_json TEXT NOT NULL,
  status TEXT NOT NULL DEFAULT 'active', stale INTEGER NOT NULL DEFAULT 0,
  stale_reason TEXT, target_commit TEXT NOT NULL,
  FOREIGN KEY(from_node_id) REFERENCES node(node_id), FOREIGN KEY(to_node_id) REFERENCES node(node_id),
  UNIQUE(repository_id, target_commit, from_node_id, to_node_id, edge_type, relation_key)
);
CREATE TABLE IF NOT EXISTS evidence (
  evidence_id TEXT PRIMARY KEY, repository_id TEXT NOT NULL, evidence_type TEXT NOT NULL,
  file_path TEXT, start_line INTEGER, end_line INTEGER, from_node_id TEXT,
  to_node_id TEXT, source_revision TEXT NOT NULL, snippet_hash TEXT,
  snippet TEXT, extractor TEXT NOT NULL, created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS node_semantic (
  semantic_id TEXT PRIMARY KEY, node_id TEXT NOT NULL, repository_id TEXT NOT NULL,
  summary TEXT NOT NULL, business_terms_json TEXT NOT NULL, semantic_source TEXT NOT NULL,
  evidence_refs_json TEXT NOT NULL, status TEXT NOT NULL, stale_reason TEXT,
  target_commit TEXT NOT NULL, FOREIGN KEY(node_id) REFERENCES node(node_id),
  UNIQUE(node_id, target_commit)
);
CREATE TABLE IF NOT EXISTS semantic_fts (
  normalized_term TEXT NOT NULL, repository_id TEXT NOT NULL, concept_id TEXT,
  nodes_json TEXT NOT NULL, status TEXT NOT NULL, stale_reason TEXT,
  target_commit TEXT NOT NULL, PRIMARY KEY(normalized_term, repository_id, target_commit)
);
CREATE TABLE IF NOT EXISTS analysis_runs (
  run_id TEXT PRIMARY KEY, repository_id TEXT NOT NULL, target_commit TEXT NOT NULL,
  status TEXT NOT NULL, coverage_json TEXT NOT NULL DEFAULT '{}',
  failure_reason TEXT, created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
  completed_at TEXT
);
CREATE INDEX IF NOT EXISTS edge_from_idx ON edge(from_node_id);
CREATE INDEX IF NOT EXISTS edge_to_idx ON edge(to_node_id);
CREATE INDEX IF NOT EXISTS node_file_idx ON node(repository_id, file_path, target_commit);
CREATE INDEX IF NOT EXISTS semantic_term_idx ON semantic_fts(repository_id, normalized_term, status);

CREATE TRIGGER IF NOT EXISTS evidence_immutable_update
BEFORE UPDATE ON evidence
BEGIN
  SELECT RAISE(ABORT, 'evidence is immutable');
END;
CREATE TRIGGER IF NOT EXISTS evidence_immutable_delete
BEFORE DELETE ON evidence
BEGIN
  SELECT RAISE(ABORT, 'evidence is immutable');
END;
