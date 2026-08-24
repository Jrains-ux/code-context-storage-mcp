# Query traceability fixtures

These manifests are immutable test metadata. They are not database seeds and
are consumed only by public MCP/stdio tests. The current public server has no
natural-language query or trace readback operation, so those assertions are
recorded as protocol gaps rather than inferred from private storage.

The three scenarios are `unique_accepted`, `ambiguous_context`, and
`no_trusted_mapping`. Real-project checks use
`E:\Download\spring-boot-demo-master\spring-boot-demo-29-1` through public
`ingest` only; no source file is read by these tests.

