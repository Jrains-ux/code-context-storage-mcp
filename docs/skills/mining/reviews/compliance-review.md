# Compliance Review: mining

## Result

The contract enforces one immutable full `target_commit`, exclusive output roots, read-only upstream handoffs, Code Mining before Business Mining, durable process logs, failure propagation, and same-commit resume identity.

## Storage Boundary

Mining uses no direct Store, handler, migration, or `sqlite3` import. Storage interaction remains owned by the existing MCP adapters in worker Skills.

## Remaining Risk

The contract test validates manifest-level orchestration. A real run still depends on configured worker and MCP tool availability.
