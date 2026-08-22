# Mine Business Knowledge

## Input

The input root is `<repository_path>/docs/code-context/<repository_id>/<target_commit>/`. Required inputs are `bootstrap/global-manifest.json`, selected completed `code-mining/modules/<module_id>/manifest.json`, their Task Manifests, file-level decision/edge/semantic artifacts, process logs, coverage reports, and `business-mining/settings/business-mining-config.json`.

Read physical facts only through the MCP contract in [../references/mcp-tool-contract.md](../references/mcp-tool-contract.md). Read source only with `git show <target_commit>:<path>` when the structured evidence is insufficient.

## Flow

1. **Preflight**: validate repository/commit consistency, configuration, MCP availability, and Code Mining artifact completeness. Materialize `business-mining/run-manifest.json` and one Business Module Manifest per selected module. Missing manifests, reports, or required file artifacts become explicit input gaps.
2. **Fact inventory**: read Code Mining durable outputs and MCP graph facts. Produce a JSON inventory keyed by module, node, edge, evidence, term, Trigger, State, Data, and Integration. Record unresolved/failed upstream files as coverage gaps.
3. **Candidate discovery**: use symbols, routes, topics, annotations, states, data, integrations, candidate semantics, evidence, and optional immutable source inspection to propose business candidates. Write `business-candidates.json`.
4. **Directory and context**: normalize terms into `business_scope -> domain -> concept`; split each concept into contexts using entry triggers, callers, roles, state conditions, configuration, and downstream effects. Write `concepts.json` and `contexts.json`.
5. **Task planning**: create Tasks for independent candidate/context subgraphs. Do not split a path that shares a required state/data dependency or would cause two Agents to write one `biz_mapping`. Execute one Task Agent at a time.
6. **Mapping analysis**: traverse only existing MCP Edges. Generate complete candidate `biz_mapping` records with preconditions, trigger, ordered steps, state/data changes, side effects, Evidence, and derived node/edge indexes. Missing physical relations remain unresolved.
7. **Validation and persistence**: validate artifacts locally, then use Business MCP tools in order: directory/terms -> contexts -> mappings -> coverage. Retry a failed stage at most `max_retries` (default 5), preserving each failed attempt artifact.
8. **Closeout**: write coverage JSON/Markdown, update Module/Task/Run states, and complete only when all required validations and persistence responses succeeded.

## Required Mapping Semantics

`mappings.json` records `biz_mapping` candidates. Each mapping must include `mapping_id`, `biz_id`, `scope_id`, `domain_id`, `concept_id`, `context_id`, `document_type`, `title`, `requirement`, `summary`, `preconditions`, `trigger`, non-empty `steps`, `state_changes`, `data_changes`, `side_effects`, derived `nodes`/`edges`, `evidence_refs`, `source`, `status`, and `confidence`.

`steps[]` is the business-process source of truth. Each step includes `step_id`, order, type, business summary, `node_ids`, `edge_ids`, `depends_on`, and `evidence_refs`. Top-level `nodes` and `edges` must be derivable from step references.

## Failure Handling

Invalid commit scope, missing Code Mining artifacts, invalid references, or MCP failure mark the corresponding stage `failed`, with reason and attempt number written to JSON and the process log. Retry only the failed stage. After five failed attempts retain the failed artifacts, mark the run incomplete, and do not present a completed business mapping.

## Verification

```powershell
python scripts/validate_artifacts.py --run-manifest <run-manifest.json> --candidates <business-candidates.json> --concepts <concepts.json> --contexts <contexts.json> --mappings <mappings.json>
python scripts/validate_skill_structure.py
```
