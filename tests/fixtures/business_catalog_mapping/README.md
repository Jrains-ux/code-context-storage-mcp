# Business catalog and mapping black-box fixture

This fixture is loaded only through the public MCP stdio tools. It contains one
repository, one published synthetic snapshot, a three-level business catalog,
three contexts, and one candidate mapping. The real Spring Boot project is used
only by the module-05 bootstrap tests; this fixture is for controlled lifecycle,
validation, alias, snapshot, and CAS scenarios.

Expected public flow:

`ingest -> publish -> business_directory_batch_upsert -> business_contexts_batch_upsert -> business_mappings_batch_upsert -> list/search/get/confirm`

The canonical aliases under test are `list_*`, `dict_read`, `dict_write`,
`search_paths`, and `confirm`. Missing or unsupported fields must be recorded as
structured protocol gaps, never silently treated as passing.
