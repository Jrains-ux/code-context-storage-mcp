CREATE TABLE IF NOT EXISTS semantic_term_index (
  repository_id TEXT NOT NULL,
  target_commit TEXT NOT NULL,
  normalized_term TEXT NOT NULL,
  concept_id TEXT,
  node_id TEXT NOT NULL,
  semantic_id TEXT NOT NULL,
  semantic_status TEXT NOT NULL,
  semantic_source TEXT NOT NULL,
  PRIMARY KEY (repository_id, target_commit, normalized_term, concept_id, node_id, semantic_id)
);

CREATE INDEX IF NOT EXISTS semantic_term_index_lookup
  ON semantic_term_index(repository_id, target_commit, normalized_term, semantic_status);

CREATE TABLE IF NOT EXISTS idempotency_request (
  tool_name TEXT NOT NULL,
  repository_id TEXT NOT NULL,
  target_commit TEXT NOT NULL,
  client_key TEXT NOT NULL,
  payload_sha256 TEXT NOT NULL,
  result_json TEXT NOT NULL,
  PRIMARY KEY (tool_name, repository_id, target_commit, client_key)
);
