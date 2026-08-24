# MCP tools protocol fixture

This directory is used only through the public `ingest` and `publish` MCP tools.
The module tests use a separate temporary database per test, so the fixture cannot
move another repository's active snapshot pointer.  `protocol-orders` is synthetic;
the real-project boundary is exercised separately through public `ingest`.
