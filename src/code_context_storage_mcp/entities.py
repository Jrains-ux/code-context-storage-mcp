from __future__ import annotations

import json
from dataclasses import MISSING, asdict, dataclass, fields
from typing import Any, ClassVar


def _value(value: Any) -> Any:
    if isinstance(value, tuple):
        return [_value(item) for item in value]
    if isinstance(value, list):
        return [_value(item) for item in value]
    if isinstance(value, dict):
        return {key: _value(item) for key, item in value.items()}
    return value


@dataclass(frozen=True)
class Record:
    _tuple_fields: ClassVar[set[str]] = set()

    def to_record(self) -> dict[str, Any]:
        return {key: value for key, value in _value(asdict(self)).items() if value is not None}

    @classmethod
    def from_record(cls, record: dict[str, Any]):
        values = dict(record)
        for key, value in list(values.items()):
            if key.endswith("_json"):
                values[key[:-5]] = json.loads(value) if isinstance(value, str) else value
                del values[key]
        if "step_order" in values:
            values["order"] = values.pop("step_order")
        for field in cls._tuple_fields:
            if field in values:
                values[field] = tuple(values[field])
        kwargs = {}
        for field in fields(cls):
            if field.name in values:
                kwargs[field.name] = values[field.name]
            elif field.default is not MISSING:
                kwargs[field.name] = field.default
            elif field.default_factory is not MISSING:
                kwargs[field.name] = field.default_factory()
            else:
                raise KeyError(field.name)
        return cls(**kwargs)


@dataclass(frozen=True)
class EvidenceRecord(Record):
    evidence_id: str; repository_id: str; evidence_type: str; file_path: str | None = None; start_line: int | None = None; end_line: int | None = None; from_node_id: str | None = None; to_node_id: str | None = None; source_revision: str = ""; snippet_hash: str | None = None; snippet: str | None = None; extractor: str = ""; created_at: str | None = None


@dataclass(frozen=True)
class NodeRecord(Record):
    _tuple_fields = {"evidence_refs"}
    node_id: str; repository_id: str; target_commit: str; kind: str; name: str; qualified_name: str; file_path: str; start_line: int; end_line: int; language: str; payload: dict[str, Any]; evidence_refs: tuple[str, ...]; signature: str | None = None; sub_kind: str | None = None; status: str = "active"; stale: bool = False; stale_reason: str | None = None


@dataclass(frozen=True)
class EdgeRecord(Record):
    _tuple_fields = {"tags", "call_sites", "evidence_refs"}
    edge_id: str; repository_id: str; target_commit: str; from_node_id: str; to_node_id: str; edge_type: str; semantics: dict[str, Any]; evidence_level: str; is_heuristic: bool; evidence_refs: tuple[str, ...]; relation_key: str | None = None; tags: tuple[Any, ...] = (); call_sites: tuple[Any, ...] = (); confidence: float | None = None; status: str = "active"; stale: bool = False; stale_reason: str | None = None


@dataclass(frozen=True)
class SemanticRecord(Record):
    _tuple_fields = {"business_terms", "evidence_refs"}
    semantic_id: str; node_id: str; repository_id: str; target_commit: str; summary: str; business_terms: tuple[Any, ...]; semantic_source: str; evidence_refs: tuple[str, ...]; status: str; stale: bool = False; stale_reason: str | None = None; confirmed_by: str | None = None; confirmed_at: str | None = None; version: int = 1


@dataclass(frozen=True)
class BusinessScopeRecord(Record):
    _tuple_fields = {"evidence_refs"}
    scope_id: str; repository_id: str; target_commit: str; name: str; summary: str; evidence_refs: tuple[str, ...]; status: str; source: str
    display_name: str = ""; description: str = ""; snapshot_id: str | None = None


@dataclass(frozen=True)
class BusinessDomainRecord(Record):
    _tuple_fields = {"evidence_refs"}
    domain_id: str; scope_id: str; repository_id: str; target_commit: str; name: str; summary: str; evidence_refs: tuple[str, ...]; status: str; source: str
    display_name: str = ""; description: str = ""; snapshot_id: str | None = None


@dataclass(frozen=True)
class BusinessConceptRecord(Record):
    _tuple_fields = {"aliases", "entry_rules", "evidence_refs"}
    concept_id: str; domain_id: str; repository_id: str; target_commit: str; name: str; normalized_name: str; summary: str; evidence_refs: tuple[str, ...]; status: str; source: str
    concept: str = ""; display_name: str = ""; type: str = "flow"; aliases: tuple[str, ...] = (); entry_rules: tuple[Any, ...] = (); snapshot_id: str | None = None


@dataclass(frozen=True)
class BusinessContextRecord(Record):
    _tuple_fields = {"trigger_node_ids", "evidence_refs"}
    context_id: str; concept_id: str; repository_id: str; target_commit: str; name: str; summary: str; trigger_node_ids: tuple[str, ...]; evidence_refs: tuple[str, ...]; status: str; source: str; snapshot_id: str | None = None


@dataclass(frozen=True)
class BusinessDirectoryRecord(Record):
    scopes: tuple[BusinessScopeRecord, ...]; domains: tuple[BusinessDomainRecord, ...]; concepts: tuple[BusinessConceptRecord, ...]


@dataclass(frozen=True)
class BusinessMappingStepRecord(Record):
    _tuple_fields = {"node_ids", "edge_ids", "depends_on", "evidence_refs", "source_read_refs", "preconditions", "state_changes", "data_changes", "side_effects", "related_mappings"}
    step_id: str; order: int; node_ids: tuple[str, ...]; edge_ids: tuple[str, ...]; evidence_refs: tuple[str, ...]; source_read_refs: tuple[str, ...]; depends_on: tuple[str, ...]; step_type: str = "action"; summary: str = ""
    preconditions: tuple[Any, ...] = (); state_changes: tuple[Any, ...] = (); data_changes: tuple[Any, ...] = (); side_effects: tuple[Any, ...] = (); related_mappings: tuple[str, ...] = ()


@dataclass(frozen=True)
class BusinessMappingRecord(Record):
    _tuple_fields = {"preconditions", "state_changes", "data_changes", "side_effects", "nodes", "edges", "evidence_refs", "steps"}
    mapping_id: str; repository_id: str; target_commit: str; biz_id: str; scope_id: str; domain_id: str; concept_id: str; context_id: str; document_type: str; title: str; requirement: str; summary: str; preconditions: tuple[Any, ...]; trigger: dict[str, Any]; state_changes: tuple[Any, ...]; data_changes: tuple[Any, ...]; side_effects: tuple[Any, ...]; nodes: tuple[Any, ...]; edges: tuple[Any, ...]; evidence_refs: tuple[str, ...]; status: str; source: str; created_at: str; updated_at: str; steps: tuple[BusinessMappingStepRecord, ...]; confidence: float | None = None; confirmed_by: str | None = None; stale_reason: str | None = None; snapshot_id: str | None = None; decision_status: str | None = None

    def to_record(self) -> dict[str, Any]:
        record = super().to_record()
        record["steps"] = [step.to_record() for step in self.steps]
        return record

    @classmethod
    def from_record(cls, record: dict[str, Any]):
        values = dict(record)
        for key, value in list(values.items()):
            if key.endswith("_json"):
                values[key[:-5]] = json.loads(value) if isinstance(value, str) else value
                del values[key]
        values["steps"] = tuple(BusinessMappingStepRecord.from_record(step) for step in values["steps"])
        for field in cls._tuple_fields - {"steps"}:
            values[field] = tuple(values[field])
        return cls(**values)


@dataclass(frozen=True)
class BusinessCoverageRecord(Record):
    coverage_id: str; run_id: str; repository_id: str; target_commit: str; report: dict[str, Any]; status: str; recorded_at: str
