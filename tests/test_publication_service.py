from code_context_storage_mcp.store import Store
from code_context_storage_mcp.publication.contracts import PublishRequest, TransportResponse
from code_context_storage_mcp.publication.adapters import GitLabAdapter
from code_context_storage_mcp.publication.service import publish_one

class Transport:
    def __init__(self, responses): self.responses=list(responses); self.calls=0
    def request(self,*args): self.calls+=1; return self.responses[min(self.calls-1,len(self.responses)-1)]
def req(content="content",key="key"): return PublishRequest("run","repo","snapshot-1","snapshot-1","gitlab","ref",content,key)
def test_publish_result_preserves_idempotency_and_external_identity(tmp_path):
    store=Store(tmp_path/"db"); transport=Transport([TransportResponse(201,{"request_id":"request-1","version":"snapshot-1"})]); adapter=GitLabAdapter(transport)
    first=publish_one(store,req(),adapter); second=publish_one(store,req(),adapter)
    assert first.status=="published" and first.external_request_id=="request-1" and first.target_version=="snapshot-1" and second==first and transport.calls==1
def test_retryable_failure_retries_then_succeeds(tmp_path):
    store=Store(tmp_path/"db"); transport=Transport([TransportResponse(503,{}),TransportResponse(201,{"request_id":"request-2"})]); result=publish_one(store,req(key="retry"),GitLabAdapter(transport),max_retries=1); assert result.status=="published" and result.retry_count==1
def test_non_retryable_failure_does_not_retry(tmp_path):
    store=Store(tmp_path/"db"); transport=Transport([TransportResponse(400,{"code":"BAD"})]); result=publish_one(store,req(key="bad"),GitLabAdapter(transport)); assert result.status=="failed" and result.retryable is False and transport.calls==1
