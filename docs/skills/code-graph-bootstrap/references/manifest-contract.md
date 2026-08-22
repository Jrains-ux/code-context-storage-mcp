# Manifest Contract

## Global Manifest

`global-manifest.json` is the run-level index. It must contain a non-empty `repository_path`, `source_ref`, 40-character hexadecimal `target_commit`, and at least one module. It must not contain a `files` property.

Every module entry requires a unique `module_id`, a repository-relative non-empty `path`, a relative `manifest_path` beginning with `modules/`, and status `pending`, `completed`, or `failed`. Bootstrap may emit this total manifest before any module file manifest exists; Code Mining materializes the module file manifest when that module is selected.

## Module Manifest

When present, each module manifest must match the `module_id`, `module_path`, `repository_path`, and `target_commit` declared by its global entry. `files` must be non-empty. Every file requires a unique repository-relative `path`, a non-empty `language`, a 64-character hexadecimal `content_hash`, and status `pending`, `completed`, or `failed`.

Only failed files may have a `failure_reason`, and that reason must be non-empty. Pending and completed files must have `failure_reason: null` or omit it.

## Derived Statuses

- Module status is `completed` only when all files are `completed`.
- Module status is `failed` when at least one file is `failed`.
- Otherwise module status is `pending`.
- Global status is `completed` only when all modules are completed; it is `failed` when any module is failed; otherwise it is `pending`.

The validator enforces this contract. Mining may read every module but writes only its assigned module manifest and artifacts.
