# Design Review: mining

## Result

Decision: retain. Mining has a distinct cross-Skill lifecycle responsibility.

- Bootstrap remains an immutable upstream producer.
- Code Mining must complete every selected module before Business Mining can start.
- Mining owns only `mining/**` and retains the authoritative run state.
- Worker Skills retain their local manifests and failures, linked by read-only paths.

## Remaining Risk

Runtime dispatch adapters are intentionally documented rather than implemented here; the durable validator prevents invalid handoff state before a worker is dispatched.
