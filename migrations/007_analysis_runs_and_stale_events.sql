CREATE TABLE IF NOT EXISTS confirmation_audit (
  audit_id TEXT PRIMARY KEY,
  subject_type TEXT NOT NULL,
  subject_id TEXT NOT NULL,
  decision TEXT NOT NULL,
  expected_version INTEGER NOT NULL,
  result_version INTEGER NOT NULL,
  evidence_refs_json TEXT NOT NULL,
  reason TEXT NOT NULL,
  snapshot_id TEXT NOT NULL,
  created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS stale_events (
  event_id TEXT PRIMARY KEY,
  operation_id TEXT NOT NULL REFERENCES sync_operation(operation_id),
  snapshot_id TEXT NOT NULL REFERENCES snapshot_catalog(snapshot_id),
  object_type TEXT NOT NULL,
  object_id TEXT NOT NULL,
  change_kind TEXT NOT NULL CHECK (change_kind IN ('added', 'modified', 'deleted', 'renamed')),
  reason TEXT NOT NULL,
  replacement_refs_json TEXT NOT NULL DEFAULT '[]',
  created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TRIGGER IF NOT EXISTS confirmation_audit_immutable_update
BEFORE UPDATE ON confirmation_audit BEGIN SELECT RAISE(ABORT, 'confirmation audit is immutable'); END;
CREATE TRIGGER IF NOT EXISTS confirmation_audit_immutable_delete
BEFORE DELETE ON confirmation_audit BEGIN SELECT RAISE(ABORT, 'confirmation audit is immutable'); END;
CREATE TRIGGER IF NOT EXISTS stale_events_immutable_update
BEFORE UPDATE ON stale_events BEGIN SELECT RAISE(ABORT, 'stale event is immutable'); END;
CREATE TRIGGER IF NOT EXISTS stale_events_immutable_delete
BEFORE DELETE ON stale_events BEGIN SELECT RAISE(ABORT, 'stale event is immutable'); END;
