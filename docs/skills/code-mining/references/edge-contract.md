# Edge Contract

Required fields: `edge_id`, `from_node_id`, `to_node_id`, `edge_type`, `semantics`, `evidence_level`, `is_heuristic`, `evidence_refs`, `status`, `stale`. AI-created edges additionally require `confidence` and use `evidence_level=ai_inferred`, `is_heuristic=true`, `status=active`.

`call_sites` is required for `calls`, `dispatches`, `reads`, `writes`, `transforms`, `calls_external`, and `publishes`. `semantics` requires `summary`, `interaction_role`, and `impact`. `stale_reason` is required only when `stale=true`.

Allowed matrix: `Contract->Behavior:triggers`; `Trigger->Behavior:consumes`; `Behavior->Contract:intercepts`; `Behavior->Behavior:calls,dispatches,implements,overrides,registers`; `Behavior->Data:reads,writes,transforms`; `Behavior->State:uses`; `Behavior->Integration:calls_external,publishes`; `Data->Data:relates,composes`; `Data->State:typed_as`; `State->State:contains`. All other pairs are rejected.
