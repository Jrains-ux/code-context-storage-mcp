# Evaluation Result Contract

A result contains `evaluation_id`, `config_version`, `golden_set_version`,
`baseline_version`, `tool_version`, `cases`, `metrics`, `thresholds`,
`failed_cases`, `report_path`, and `status`. Every case records its repository,
target commit, tool name, operation, start and end timestamps, returned status,
truncation fields, evidence references, and error code.

Allowed top-level statuses are `passed`, `failed`, and `degraded`. A passed
result has no failed cases. Missing client token accounting requires degraded
status rather than invented zero cost.
