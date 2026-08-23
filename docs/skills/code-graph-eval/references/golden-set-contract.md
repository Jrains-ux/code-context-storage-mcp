# Golden Set Contract

The JSON artifact contains `golden_set_version` and `cases`. Each case requires
`case_id`, `repository_id`, `target_commit`, `tool_version`, `operation`,
`tool_name`, `arguments`, `expected_status`, and `expected`.

`operation` is one of `search`, `query`, or `confirm`. Expected values may name
nodes, paths, and evidence references. Inputs are read-only except a confirm
case, which must state its actor, evidence references, and expected CAS result.
No case may omit its repository, commit, or Tool version.
