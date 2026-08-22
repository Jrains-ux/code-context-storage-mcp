# Semantic FTS Candidate Index Contract

`semantic_fts` is a derived search index, not a source of truth. Code Mining writes only `node_semantic` records with `semantic_source=ai_inferred` and `status=candidate`. Storage MCP rebuilds the index automatically after `node_semantic_batch_upsert` succeeds, so human confirmation is not required before search.

Each indexed relation preserves `node_id`, `semantic_id`, `semantic_status`, and `semantic_source`. Search consumers must display or use those fields and must not treat `candidate` as `accepted`.

The `semantic_fts_rebuild` MCP tool accepts `repository_id`, `target_commit`, and optional `include_statuses` (`candidate` and `accepted`). It is intended for recovery, migration, and explicit reindexing. Rebuild is scoped by repository and commit and runs atomically.

Coverage reports distinguish semantic generation from index generation:

```json
{
  "semantic_coverage": {"total_nodes": 200, "candidate_semantics": 196, "missing_semantics": 4},
  "semantic_fts_coverage": {"candidate_semantics": 196, "indexed_semantics": 196, "unindexed_semantics": 0}
}
```
