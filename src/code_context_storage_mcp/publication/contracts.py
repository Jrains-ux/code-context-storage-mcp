from dataclasses import dataclass

@dataclass(frozen=True)
class PublishRequest:
    run_id: str; repository_id: str; source_snapshot_id: str; source_version: str
    target_type: str; target_ref: str; content: str; idempotency_key: str

@dataclass(frozen=True)
class PublishResult:
    publish_run_id: str; target_type: str; status: str; retryable: bool; retry_count: int
    external_request_id: str | None; target_version: str | None; error_code: str | None; error_message: str | None
    idempotency_key: str | None = None

@dataclass(frozen=True)
class TransportResponse:
    status_code: int; body: dict
