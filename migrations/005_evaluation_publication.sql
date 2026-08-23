CREATE TABLE IF NOT EXISTS evaluation_run (
  evaluation_run_id TEXT PRIMARY KEY, repository_id TEXT NOT NULL, target_commit TEXT NOT NULL,
  snapshot_id TEXT NOT NULL, tool_version TEXT NOT NULL, config_version TEXT NOT NULL,
  golden_set_version TEXT NOT NULL, status TEXT NOT NULL, metrics_json TEXT NOT NULL,
  threshold_results_json TEXT NOT NULL, report_uri TEXT, error_json TEXT,
  created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS evaluation_sample_result (
  evaluation_run_id TEXT NOT NULL REFERENCES evaluation_run(evaluation_run_id) ON DELETE CASCADE,
  sample_id TEXT NOT NULL, status TEXT NOT NULL, latency_ms REAL, token_cost REAL,
  expected_json TEXT NOT NULL, actual_json TEXT NOT NULL, failure_json TEXT,
  PRIMARY KEY (evaluation_run_id, sample_id)
);
CREATE TABLE IF NOT EXISTS publication_run (
  publish_run_id TEXT PRIMARY KEY, run_id TEXT NOT NULL, repository_id TEXT NOT NULL,
  source_snapshot_id TEXT NOT NULL, source_version TEXT NOT NULL, target_type TEXT NOT NULL,
  target_ref TEXT NOT NULL, idempotency_key TEXT NOT NULL, content TEXT NOT NULL, content_hash TEXT,
  status TEXT NOT NULL, retryable INTEGER NOT NULL, retry_count INTEGER NOT NULL DEFAULT 0,
  external_request_id TEXT, target_version TEXT, error_json TEXT,
  created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
  UNIQUE(target_type, idempotency_key)
);
