# Node Definition Rule Contract

`setting_up` emits `<run>/settings/node-rules.json` with `schema_version: "2.0"` and `analysis_mode: "ai_file_analysis"`. These rules guide a Code Mining AI child agent; they are not AST selectors.

Each enabled confirmed rule requires: `rule_id`, `language`, `candidate_object`, `kind`, `sub_kind`, non-empty `create_when`, `required_facts` for its kind, non-empty `do_not_create_when`, `uncertainty_policy: "unresolved"`, and source-backed evidence.

Required facts are: `Contract(contract_kind, protocol, operation)`, `Trigger(trigger_kind)`, `Behavior(declaring_type, parameter_types, return_type)`, `Data(data_kind)`, `State(state_kind, values)`, and `Integration(integration_kind, protocol)`.

Rules must state direct evidence needed for creation and insufficient signals that must not create a Node. For example, `@Autowired` alone is insufficient for an `Integration` Node when protocol and kind are unknown. In that case Mining records `unresolved`, with evidence, rather than inventing a Node or payload.

Only direct source, annotation, interface-definition, or version-controlled configuration facts may populate a Node payload. AI-inferred responsibilities and call intent are not Node facts.
