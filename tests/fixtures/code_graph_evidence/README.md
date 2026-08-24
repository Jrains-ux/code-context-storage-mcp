# Code graph evidence black-box fixture

This fixture is loaded only through the public MCP stdio `ingest` and `publish`
tools. It is synthetic and does not represent the real Spring Boot repository's
parsed graph. Fixed identifiers make snapshot and idempotency assertions stable.
