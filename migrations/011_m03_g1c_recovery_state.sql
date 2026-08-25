ALTER TABLE analysis_run ADD COLUMN checkpoint_json TEXT;
ALTER TABLE analysis_run ADD COLUMN lease_owner TEXT;
ALTER TABLE analysis_run ADD COLUMN lease_expires_at TEXT;
ALTER TABLE analysis_run ADD COLUMN resume_of_operation_id TEXT;
CREATE INDEX IF NOT EXISTS analysis_run_lease_idx
  ON analysis_run(status, lease_expires_at);
