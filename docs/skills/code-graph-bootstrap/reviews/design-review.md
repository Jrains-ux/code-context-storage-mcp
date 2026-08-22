# Design Review: code-graph-bootstrap

## Result

Decision: retain. Score: 8/8.

| Question | Result | Rationale |
| --- | --- | --- |
| Should this be a skill? | Pass | Full repository inventory is repeatable, has clear triggers, and has fixed outputs. |
| Is the boundary correct? | Pass | Bootstrap owns manifests and coverage; Mining owns graph extraction. |
| Is the workflow real? | Pass | Revision freezing, deterministic discovery, task dispatch, and state aggregation are required execution decisions. |
| Are triggers precise? | Pass | Initial/re-inventory and coverage audit are included; extraction and incremental sync are excluded. |
| Is validation a real gate? | Pass | The validator computes expected module/global status and fails invalid ownership or state. |
| Does failure handling match risk? | Pass | Unresolvable revisions, unavailable Mining, ambiguous ownership, and failed files prevent completion. |
| Can an agent execute deterministically? | Pass | Inputs, ownership, files, statuses, and output locations are declared. |
| Are constraints balanced? | Pass | Mining can read cross-module code but cannot mutate another module's accounting records. |

## Counterfactual Check

- Without deterministic module/file discovery, agents could omit or double-own files; coverage would be unreliable. Keep the script-owned inventory step.
- Without per-file statuses, a module could be marked complete despite unprocessed source. Keep the module manifest as the file-status source of truth.
- Without cross-module read access, Mining would miss inter-module calls and contracts. Keep read access unrestricted while retaining write ownership.

## Known Follow-up

The Mining Skill must define its artifact schema and its permitted module-manifest update protocol before real runs. Bootstrap intentionally treats that as an external prerequisite rather than duplicating Mining's extraction rules.
