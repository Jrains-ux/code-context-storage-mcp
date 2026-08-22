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
| Mining Skill location | yes | Readable instruction file and declared artifact/status contract. |

## Preconditions

1. Confirm `repository_path` is a Git worktree: `git -C <repository_path> rev-parse --show-toplevel`.
2. Resolve `source_ref` to one commit: `git -C <repository_path> rev-parse <source_ref>^{commit}`.
3. Verify the working tree does not affect the selected revision. Scan source files from `target_commit`, not uncommitted content.
4. Verify the Mining Skill is readable and states how it writes artifacts and updates the assigned module manifest.
5. Verify the templates, contract, and validator listed in [../SKILL.md](../SKILL.md) exist.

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

4. Hand off the total manifest to Code Mining.
   - The current Bootstrap Skill invocation owns and generates `global-manifest.json` and its module boundary entries. Code Mining receives the total manifest, selects one module, materializes `modules/<module_id>/manifest.json`, and owns that module's file statuses and artifacts.
   - Code Mining performs the second split from Module to Task and then processes one file per serial child Agent.
   - Verification: wait for every subagent and rerun the validator.

5. Aggregate statuses without changing file ownership.
   - Derive every module status from its file statuses, then derive the global status from module statuses.
   - Produce `coverage-report.json` and `coverage-report.md` with file coverage, module completion rate, failed files, failure reasons, and incomplete modules.
   - Verification: rerun the validator. A `completed` global status requires zero failed and zero pending files.

## Outputs

| Artifact | Location | Owner |
| --- | --- | --- |
| Global run manifest | `<docs-root>/bootstrap/global-manifest.json` | Bootstrap |
| Node rules | `<docs-root>/bootstrap/settings/node-rules.json` | Bootstrap `setting_up` |
| Module manifest | `<docs-root>/code-mining/modules/<module_id>/manifest.json` | Code Mining materializes and updates for its selected module |
| Mining artifacts | `<docs-root>/code-mining/artifacts/<module_id>/` | Code Mining |
| Coverage report | `<docs-root>/bootstrap/coverage-report.json` and `.md` | Bootstrap |

`<docs-root>` is `<repository_path>/docs/code-context/<repository_id>/<target_commit>`. See [Skill Output Contract](../../../skill-output-contract.md).

## Failure Handling

| Condition | Required action |
| --- | --- |
| Git ref cannot resolve | Stop; do not create a partial run. |
| Mining Skill is unavailable | Stop before dispatch and report the missing dependency. |
| File has zero or multiple module owners | Stop and report the file-assignment conflict. |
| Mining subagent cannot process a file | Mark that file `failed` with a reason; module and global run cannot be `completed`. |
| Subagent writes another module's manifest | Reject the update and fail the run for ownership violation. |
| Validator fails | Do not claim completion; fix the manifest or report the blocking errors. |
