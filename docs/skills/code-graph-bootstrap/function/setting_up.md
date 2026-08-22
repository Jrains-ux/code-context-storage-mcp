# Discover Node Rules

## Purpose

Discover AI-executable Node Definition Rules that Code Mining child agents will use to analyze one complete file at a time. This operation defines node discovery only. It does not extract nodes, create edges, write graph storage, or generate semantic explanations.

## Inputs

| Input | Required | Rule |
| --- | --- | --- |
| `run_directory` | yes | `<repository_path>/docs/code-context/<repository_id>/<target_commit>/bootstrap/`, containing a valid `global-manifest.json`. |
| `settings_mode` | no | `new` by default; `update` preserves confirmed rules unless a replacement is evidenced. |
| `sample_limit_per_pattern` | no | Positive integer; default `3`. It limits representative samples, not later Code Mining coverage. |

## Preconditions

1. Verify the run directory with:

   ```powershell
   python scripts/validate_manifests.py --run-directory <run_directory>
   ```

2. Verify [../templates/node-rules.json](../templates/node-rules.json), [../references/node-rule-contract.md](../references/node-rule-contract.md), and [../scripts/validate_node_rules.py](../scripts/validate_node_rules.py) are readable.
3. Read the global and every module manifest. Use their file paths and languages as the complete inventory boundary.

Stop if the Manifest validator fails. Do not discover rules from an incomplete or invalid file inventory.

## Procedure

1. Profile only the inventory metadata first.
   - Group files by language, path, extension, and filename pattern.
   - Identify build descriptors, dependency descriptors, configuration files, and explicit contract/schema files.
   - Do not treat a path or filename as sufficient evidence for a confirmed rule.

2. Select representative samples.
   - For every candidate pattern, select at most `sample_limit_per_pattern` source samples from distinct modules or directories when available.
   - Read the build/configuration evidence and selected source samples.
   - Record the file and source location that support every rule.

3. Produce candidate node rules.
   - Start from [../templates/node-rules.json](../templates/node-rules.json).
   - Each rule must declare one `kind`: `Contract`, `Trigger`, `Behavior`, `Data`, `State`, or `Integration`.
   - Each rule must declare a `candidate_object`, fine-grained `sub_kind`, `create_when`, `do_not_create_when`, required direct facts, `uncertainty_policy: unresolved`, and source evidence.
   - A rule may be `candidate` when evidence is insufficient; only `confirmed` rules are consumable by Code Mining.

4. Confirm rules using evidence.
   - Confirm a rule only when representative source/configuration evidence supports both creation conditions and required direct facts.
   - Keep uncertain patterns as `candidate`; never rewrite them as a broad catch-all rule.
   - Generic language rules such as Java classes and methods may be confirmed when the language exists in the Manifest.

5. Write settings artifacts.
   - Write `<run_directory>/settings/node-rules.json` containing only `confirmed` rules.
   - Write `<run_directory>/settings/node-rules-candidates.json` containing non-confirmed rules and their evidence.
   - Write `<run_directory>/settings/setting-up-report.md` with detected languages, inspected sample paths, confirmed rules, candidate rules, and known gaps.

6. Validate the confirmed rules.

   ```powershell
   python scripts/validate_node_rules.py --rules-file <run_directory>/settings/node-rules.json
   ```

   Code Mining may consume the settings only when the command exits `0`.

## Output Contract

| Artifact | Location | Consumer |
| --- | --- | --- |
| Confirmed Node Definition Rules | `<run_directory>/settings/node-rules.json` | Code Mining file-analysis child agent |
| Candidate rules | `<run_directory>/settings/node-rules-candidates.json` | Future `setting_up` update run / reviewer |
| Discovery report | `<run_directory>/settings/setting-up-report.md` | Human reviewer |

The Bootstrap subtree is fixed below `<repository_path>/docs/code-context/<repository_id>/<target_commit>/`. See [Skill Output Contract](../../../skill-output-contract.md).

Code Mining assigns every pending file to one serial AI child agent. The agent must read the complete immutable file, apply every enabled confirmed rule for its language, and produce a decision ledger. Each identified source candidate is exactly one of `node_created`, `not_a_node`, `deduplicated`, or `unresolved`; unresolved items require evidence and a reason.

## Failure Handling

| Condition | Required action |
| --- | --- |
| Manifest is invalid | Stop; do not write settings. |
| Pattern has only filename evidence | Keep it out of confirmed rules; record it as a candidate. |
| Rule cannot establish direct required facts | Keep it as a candidate and explain the missing source/configuration evidence. |
| Rule lacks creation or exclusion conditions | Reject it from confirmed output. |
| Rule validation fails | Do not hand off settings to Code Mining. |

## Gotchas

- This operation discovers node rules only. Do not add edge rules, payload extraction mappings, graph writes, or semantic inference.
- Do not emit vague category labels such as “service-like class”. State concrete source-evidenced creation and exclusion conditions.
- Do not claim a rule covers a framework merely because the dependency exists; confirm it with relevant source or configuration evidence.
