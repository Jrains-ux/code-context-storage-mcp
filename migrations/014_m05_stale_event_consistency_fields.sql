-- M05: Consistency observability fields for stale events.
ALTER TABLE stale_event ADD COLUMN resolved_at TEXT;
ALTER TABLE stale_event ADD COLUMN dismissed INTEGER NOT NULL DEFAULT 0;
ALTER TABLE stale_event ADD COLUMN status TEXT NOT NULL DEFAULT 'active';
