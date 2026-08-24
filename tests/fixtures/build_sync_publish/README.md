# Build/Sync/Publish black-box fixtures

This fixture namespace is reserved for the execution of
`2026-08-23-code-context-mvp-test-05-build-sync-publish.md` and
`2026-08-24-code-context-mvp-blocker-resolution-05-build-sync-publish.md`.

## Real project

- `repository_id`: `spring-boot-demo-29-1`
- `repository_path`: `E:\Download\spring-boot-demo-master\spring-boot-demo-29-1`
- access: public Bootstrap/Sync/Skill/MCP entry only
- mutation policy: read-only; no source files may be changed
- revision: not established; the directory-level inspection found no `.git`

The current public `ingest` scanner returns a deterministic
`content:<sha256>` revision. The hash covers normalized relative paths and
file bytes. No Git SHA is fabricated.

The parser adapter emits Java/XML/config `node`, `edge`, `node_semantic` and
`evidence` artifacts into the same staging snapshot. The public sequence is:

`ingest -> job/status -> detect_conflicts -> check_coverage -> publish -> status`

`stale_event` reads A/M/D/R stale records and `evidence_verify` verifies
evidence IDs against repository and revision context.

## Synthetic boundary fixtures

Synthetic fixtures are allowed only for invalid artifacts, CAS/concurrency,
failure/cancellation, and stale-recovery fault injection. They must never be
reported as evidence that the real project was bootstrapped successfully.

Reserved namespaces:

- `bsp-base-001`: valid base manifest
- `bsp-add-002`: added file/node/edge
- `bsp-modify-002`: modified file/semantic/evidence
- `bsp-delete-002`: deleted file/node/edge
- `bsp-rename-002`: renamed file/node
- `bsp-invalid-*`: schema, reference, hash, coverage, and conflict failures
- `failure-*`: explicit `failure_injection.stage=parser|storage|git|publish`
- `checkpoint-*`: failed run checkpoint and same-target `job action=resume`

## Public entry requirement

The black-box probe uses the installed `code-context-storage-mcp` stdio
entrypoint. Tests invoke only MCP tools; no test reads the real project's
source. Failure injection and A/M/D/R recovery remain synthetic because the
real project is immutable during E2E validation.
