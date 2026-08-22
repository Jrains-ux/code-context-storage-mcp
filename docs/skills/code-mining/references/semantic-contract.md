# Node Semantic Contract

Code Mining emits only candidate semantic records. It never creates a full-text index and never marks a semantic record accepted.

Required fields are `semantic_id`, `node_id`, `summary`, `business_terms`, `semantic_source`, `evidence_refs`, and `status`.

`business_terms` is a non-empty array. Every entry contains `term`, `normalized_term`, `match_type`, and non-empty `evidence_refs`; `concept_id` is optional. Code Mining sets `semantic_source` to `ai_inferred` and `status` to `candidate`. Evidence references must point to evidence staged for the corresponding immutable Git commit.
