# Run Mining

## Procedure

1. Validate the Bootstrap handoff, its full `target_commit`, `global-manifest.json`, and node rules when supplied.
2. Create `mining/run-manifest.json` and append the Bootstrap result to `mining/process-log.md`.
3. Dispatch Code Mining for the selected modules and record `code_mining_running` before dispatch.
4. Validate Code Mining manifests, artifacts, and coverage. Record a completion entry only when every required module is completed.
5. Dispatch Business Mining only for completed selected modules. A required Code Mining failure sets `business_mining.status=blocked`.
6. Validate Business Mining artifacts and persistence responses; preserve its local failure state and reflect the dependency result in the top-level manifest.
7. Write `mining/coverage-report.json` and `mining/coverage-report.md`.
8. Set `completed` only after every required stage succeeds. Retry only the failed stage and never exceed `max_retries`.

## Handoff

Bootstrap returns `{repository_id, target_commit, bootstrap_directory, global_manifest, node_rules}`. Mining validates the handoff read-only and returns its own `mining/` directory. Worker Skills own their respective output directories.
