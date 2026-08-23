# Design Review: code-graph-bootstrap

## Result

Decision: retain. Score: 8/8.

| Question | Result | Rationale |
| --- | --- | --- |
| Should this be a skill? | Pass | Full repository inventory is repeatable, has clear triggers, and has fixed outputs. |
| Is the boundary correct? | Pass | Bootstrap owns manifests and coverage; Mining owns graph extraction. |
| Is the workflow real? | Pass | Revision freezing, deterministic discovery, local validation, and Bootstrap closeout are required execution decisions. |
| Are triggers precise? | Pass | Initial/re-inventory and coverage audit are included; extraction and incremental sync are excluded. |
| Is validation a real gate? | Pass | The validator computes expected module/global status and fails invalid ownership or state. |
| Does failure handling match risk? | Pass | Unresolvable revisions, ambiguous ownership, invalid manifests, and invalid node rules prevent Bootstrap completion. |
| Can an agent execute deterministically? | Pass | Inputs, ownership, files, statuses, and output locations are declared. |
| Are constraints balanced? | Pass | Mining can read cross-module code but cannot mutate another module's accounting records. |

## Counterfactual Check

- Without deterministic module/file discovery, agents could omit or double-own files; coverage would be unreliable. Keep the script-owned inventory step.
- Without per-file statuses, a module could be marked complete despite unprocessed source. Keep the module manifest as the file-status source of truth.
- Without a read-only handoff, downstream workers could mutate Bootstrap inventory. Keep the handoff immutable while retaining downstream read access.

## Known Follow-up

Mining owns downstream scheduling and cross-Skill state. Bootstrap intentionally returns only its validated inventory and node-rule handoff.
