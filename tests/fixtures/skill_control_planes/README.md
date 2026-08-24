# Skill control-plane black-box evidence

Discovery command:

```text
fastmcp list --command code-context-storage-mcp --json --timeout 10
```

Implemented public runner tools:

```text
skill_trigger, skill_status, skill_events
```

The runner emits `skill.trigger`, `skill.parsed`, `mcp.request`,
`mcp.response`, and terminal `skill.completed`/`skill.failed` events. It
dispatches only through the public ToolRouter boundary and never imports the
store, SQLite, filesystem scanner, or Git subprocess.

Real-project evidence is limited to:

```text
skill_trigger(bootstrap)
-> ingest -> job -> detect_conflicts -> check_coverage -> publish -> status
```

The project has no `.git`; its public revision is `content:<sha256>`. The
project directory is read-only and no source was inspected by these tests.

Synthetic-only classifications:

```text
SYNTHETIC_E2E
BLACKBOX_UNPROVABLE_MINING
BLACKBOX_UNPROVABLE_KNOWLEDGE_GENERATE
BLACKBOX_UNPROVABLE_EVALUATION_RUN
BLACKBOX_UNPROVABLE_ADMIN
BLACKBOX_UNPROVABLE_DIRECT_ACCESS_AUDIT
BLACKBOX_UNPROVABLE_TRACE_PERSISTENCE
```

The remaining classifications mean that no public downstream entry or
cross-process audit readback exists. Fixtures do not substitute for those
public capabilities. `KNOWLEDGE_GENERATE_MCP_COMMAND` remains an explicit
environment dependency and is not treated as a pass when absent.
