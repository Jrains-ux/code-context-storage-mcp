# Node Contract

`node` stores code facts only. It does not store an AI-inferred or human-confirmed business conclusion, inferred purpose, precondition, call intent, or runtime observation. Those belong to `node_semantic`, `edge.semantics`, or a runtime-observation system.

Every node requires `node_id`, `repository_id`, `kind`, `name`, `qualified_name`, `file_path`, `start_line`, `end_line`, `language`, `payload`, `evidence_refs`, `status`, and `stale`. `sub_kind` is optional. `signature` is required for Java `Behavior` sub-kinds containing `method` or `constructor`; it is not required for a `service_class`, `handler_class`, or comparable class-level behavior. `stale_reason` is required only when `stale=true`. IDs are `node:{repository_id}:{kind}:{sub_kind}:{canonical_key}`. Java methods use erased fully-qualified parameter types in `canonical_key`; classes use their qualified name.

Allowed kinds: `Contract`, `Trigger`, `Behavior`, `Data`, `State`, `Integration`. `payload` contains the applicable static fields supplied by the repository schema. Each node must cite non-empty evidence references.

## Required Payload Fields

| kind | Required payload fields |
| --- | --- |
| `Contract` | `contract_kind`, `protocol`, `operation` |
| `Trigger` | `trigger_kind` |
| `Behavior` | `declaring_type`, `parameter_types`, `return_type` |
| `Data` | `data_kind` |
| `State` | `state_kind`, `values` |
| `Integration` | `integration_kind`, `protocol` |

## Payload Schema

`payload` is not free JSON. It contains only direct source, annotation, interface-definition, or version-controlled configuration facts. For each `kind`, the permitted optional fields are:

| kind | Optional fields |
| --- | --- |
| `Contract` | `request_schema_ref`, `response_schema_ref`, `event_schema_ref`, `version` |
| `Trigger` | `http_method`, `route`, `topic`, `consumer_group`, `schedule`, `event_type`, `binding_config_ref` |
| `Behavior` | `annotations`, `modifiers`, `declared_exceptions`, `transaction_annotation` |
| `Data` | `fields`, `table_name`, `column_mappings`, `serialization_format`, `cache_key_pattern`, `schema_ref` |
| `State` | `initial_values`, `terminal_values`, `declared_transition_refs`, `state_machine_ref` |
| `Integration` | `client_type`, `operation`, `endpoint_config_ref`, `topic`, `timeout_config_ref`, `retry_config_ref`, `auth_config_ref` |

Any repository-specific extension must use a namespace key such as `spring.binding_name` or `mybatis.mapper_ref`; bare unlisted keys are rejected. Sensitive values are never copied into payload: store a controlled configuration reference such as `config:application.yml#payments.endpoint` instead.

`status` is one of `active`, `deprecated`, or `rejected`. `stale` is boolean and is independent of `status`.
