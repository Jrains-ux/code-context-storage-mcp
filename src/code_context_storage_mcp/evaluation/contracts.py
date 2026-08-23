from dataclasses import dataclass, field
import re

HEX40 = re.compile(r"^[0-9a-fA-F]{40}$")

@dataclass(frozen=True)
class EvaluationRequest:
    repository_id: str
    target_commit: str
    snapshot_id: str
    tool_version: str
    config_version: str
    golden_set_version: str
    samples: list[dict] = field(default_factory=list)
    evaluation_run_id: str | None = None

@dataclass(frozen=True)
class EvaluationRunResult:
    evaluation_run_id: str
    status: str
    metrics: dict
    failed_samples: list[dict]
    threshold_results: dict
    report_uri: str | None
    next_action: str
    samples: list[dict] = field(default_factory=list)

    @classmethod
    def from_row(cls, row: dict, samples: list[dict]):
        return cls(row["evaluation_run_id"], row["status"], row.get("metrics", {}), row.get("failed_samples", []), row.get("threshold_results", {}), row.get("report_uri"), row.get("next_action", "return_to_caller"), samples)

def validate_sample(sample: dict) -> dict:
    if not isinstance(sample, dict): raise ValueError("sample must be an object")
    for key in ("sample_id", "query", "expected_node_ids"):
        if not sample.get(key): raise ValueError(f"sample requires {key}")
    if not isinstance(sample["expected_node_ids"], list): raise ValueError("expected_node_ids must be an array")
    return sample

def validate_request(request: EvaluationRequest) -> EvaluationRequest:
    for key in ("repository_id", "snapshot_id", "tool_version", "config_version", "golden_set_version"):
        if not getattr(request, key): raise ValueError(f"{key} is required")
    if not HEX40.fullmatch(request.target_commit): raise ValueError("target_commit must be a 40-character hexadecimal commit")
    if not request.samples: raise ValueError("samples must not be empty")
    for sample in request.samples: validate_sample(sample)
    return request

def result_from_row(row: dict, samples: list[dict]) -> EvaluationRunResult:
    return EvaluationRunResult.from_row(row, samples)
