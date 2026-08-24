# Consistency MVP gates fixture

This fixture is used only through the public MCP stdio contract. It models one
published snapshot containing nodes, an edge, node semantics, evidence, and a
candidate business mapping. The fixture is intentionally small so every
reference can be checked in a black-box test.

The real Spring Boot project is not copied or modified by these tests. Its
public ingest path is exercised separately and its current result is recorded
as file-level only.
