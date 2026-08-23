# Output Contract

The top-level result contains:

`run_id`, `repository_id`, `target_commit`, `owner_skill`, `stage`, `status`,
`confidence`, `documents`, `evidence_refs`, `failures`, `truncated`, and
`next_action`. `owner_skill` is always `code-graph-knowledge`; `stage` is
`business`, `technical`, or `aggregation`. Status is one of `completed`, `partial`,
`needs_user_selection`, or `failed`.

Each `documents[]` item contains `document_id`, `scope_id`, `relative_path`,
`format`, `content`, `status`, `confidence`, and `evidence_refs`. `relative_path`
is repository-relative and cannot be absolute or escape its output root. Content is
returned Markdown; returning it does not persist it.

Every confirmed claim must have at least one evidence reference. Candidate and
`ai_inferred` claims keep their original status and confidence. A partial result
must set `truncated=true` or include a failure explaining why it is partial. A
failure must include `code`, `message`, `retryable`, and `details`; `next_action`
must be `return_to_caller`, `needs_review`, `retry`, or `stop`.
### Publication References

Knowledge generation remains an in-memory result. `publication_refs` is optional and is populated only after the Publication service records a successful publication; an empty array does not mean that external publication occurred.
