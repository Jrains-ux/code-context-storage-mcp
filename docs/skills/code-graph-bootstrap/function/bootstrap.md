# Bootstrap Repository Inventory

## Inputs

Collect these inputs before changing files:

| Input | Required | Rule |
| --- | --- | --- |
| `repository_path` | yes | Existing local Git repository. |
| `source_ref` | yes | Branch, tag, or commit resolvable by Git. |
| `output_dir` | no | Compatibility alias; if supplied it must equal `<repository_path>/docs/code-context/<repository_id>/<target_commit>/bootstrap`. |
| `repository_id` | yes | Stable identifier used in the canonical docs output path. |
| `include_paths` | no | Relative paths to include; default is supported source files in the repository. |
| `exclude_paths` | no | Relative paths to exclude. |
| `languages` / `parser_config` | no | Supported language and parser configuration. |

## Preconditions

1. Confirm `repository_path` is a Git worktree: `git -C <repository_path> rev-parse --show-toplevel`.
2. Resolve `source_ref` to one commit: `git -C <repository_path> rev-parse <source_ref>^{commit}`.
3. Verify the working tree does not affect the selected revision. Scan source files from `target_commit`, not uncommitted content.
4. Verify the templates, contract, and validator listed in [../SKILL.md](../SKILL.md) exist.

Stop before dispatch if any precondition fails.

## Procedure

1. Resolve `source_ref` to `target_commit` and create `<repository_path>/docs/code-context/<repository_id>/<target_commit>/bootstrap/`.
   - Record the repository root, selected ref, target commit, include/exclude rules, language configuration, and creation time.
   - Verification: `target_commit` is a full Git commit SHA.

2. Create the module split plan before writing Module Manifests.
   - Give the module-splitting Agent only the immutable repository inventory, file paths, languages, build descriptors, directory structure, and configuration metadata. It may inspect build/configuration evidence, but it must not analyze individual source semantics as part of this boundary decision.
   - The Agent writes `templates/module-plan.json`, proposing module paths and assigning every in-scope file exactly once. It must record `rationale`, `unassigned_files`, and `ambiguous_files` instead of guessing.
   - A deterministic validator/materializer verifies complete, non-overlapping ownership and writes the manifests. The validator, not the Agent, is authoritative for file ownership.

3. Generate the total manifest using the templates.
   - Write `global-manifest.json` with one entry per module containing `module_id`, `path`, `manifest_path`, and aggregate status only.
   - Do not write per-module manifests in Bootstrap. The total manifest records the already-decided module `path` and `manifest_path`; Code Mining materializes that module's file manifest when it starts.
   - Verification: run:

   ```powershell
   python scripts/validate_manifests.py --run-directory <repository_path>/docs/code-context/<repository_id>/<target_commit>/bootstrap
   ```

4. Close out Bootstrap-owned artifacts.
   - Validate `global-manifest.json`.
   - Validate `settings/node-rules.json` when `setting_up` is requested.
   - Write `bootstrap/coverage-report.json` and `bootstrap/coverage-report.md`.
   - Return `repository_id`, full `target_commit`, `bootstrap_directory`, `global_manifest`, and `node_rules` as a read-only handoff. Downstream Mining scheduling, waiting, and aggregation are owned by Mining Skill.
   - Verification: rerun the Bootstrap validators. Bootstrap completes when its own inventory, module, and rule checks pass.

## Outputs

| Artifact | Location | Owner |
| --- | --- | --- |
| Global run manifest | `<docs-root>/bootstrap/global-manifest.json` | Bootstrap |
| Node rules | `<docs-root>/bootstrap/settings/node-rules.json` | Bootstrap `setting_up` |
| Handoff | `repository_id`, `target_commit`, `bootstrap_directory`, `global_manifest`, `node_rules` | Bootstrap, read-only to downstream Skills |
| Coverage report | `<docs-root>/bootstrap/coverage-report.json` and `.md` | Bootstrap |

`<docs-root>` is `<repository_path>/docs/code-context/<repository_id>/<target_commit>`. See [Skill Output Contract](../../../skill-output-contract.md).

## Failure Handling

| Condition | Required action |
| --- | --- |
| Git ref cannot resolve | Stop; do not create a partial run. |
| File has zero or multiple module owners | Stop and report the file-assignment conflict. |
| Invalid global manifest or node rules | Stop and report the Bootstrap validation failure. |
| Validator fails | Do not claim completion; fix the manifest or report the blocking errors. |
