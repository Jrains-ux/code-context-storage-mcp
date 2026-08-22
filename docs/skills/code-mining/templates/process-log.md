# Code Mining Process Log

## File

- `file_path`: `<repository-relative-path>`
- `target_commit`: `<full-git-commit-sha>`
- `agent_id`: `<serial-agent-id>`
- `started_at`: `<timestamp>`

## Stage Handoffs

### Source Read

- `status`: `completed|failed`
- `full_file_read_confirmed`: `true|false`
- `source_ref`: `git:<target_commit>:<file_path>`
- `notes`: `<short factual note>`

### Node Analysis

- `status`: `completed|failed`
- `artifact`: `node-analysis.json`
- `decision_counts`: `<node_created/not_a_node/deduplicated/unresolved counts>`
- `unresolved_items`: `<ids and reasons>`

### Node Persistence

- `status`: `completed|failed`
- `mcp_validation`: `<request/result reference>`
- `mcp_commit`: `<request/result reference>`

### Edge And Semantic Analysis

- `status`: `completed|failed`
- `artifact`: `ai-analysis-result.json`
- `analysis_units`: `<counts by terminal status>`

### Edge And Semantic Persistence

- `status`: `completed|failed`
- `mcp_results`: `<request/result references>`

## Final Handoff

- `file_status`: `completed|failed`
- `failure_reason`: `<required when failed>`
- `next_action`: `<retry stage or proceed>`
