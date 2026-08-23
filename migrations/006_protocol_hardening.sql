ALTER TABLE idempotency_request ADD COLUMN status TEXT NOT NULL DEFAULT 'succeeded';
ALTER TABLE idempotency_request ADD COLUMN owner_id TEXT;
ALTER TABLE idempotency_request ADD COLUMN error_json TEXT;
ALTER TABLE idempotency_request ADD COLUMN created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP;
ALTER TABLE idempotency_request ADD COLUMN updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP;

CREATE INDEX IF NOT EXISTS idempotency_status_idx
  ON idempotency_request(tool_name, repository_id, target_commit, status);
