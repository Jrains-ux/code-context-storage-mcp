from code_context_storage_mcp.publication.adapters import GitLabAdapter, FeishuWikiAdapter, RagflowAdapter
from code_context_storage_mcp.publication.contracts import PublishRequest, TransportResponse

class Transport:
    def __init__(self,response): self.response=response; self.calls=[]
    def request(self,*args): self.calls.append(args); return self.response

def request(target="target"): return PublishRequest("run-1","repo","snapshot-1","snapshot-1","gitlab",target,"content","key-1")
def test_adapters_map_success_and_provider_identity():
    for adapter_type in (GitLabAdapter,FeishuWikiAdapter,RagflowAdapter):
        adapter=adapter_type(Transport(TransportResponse(201,{"request_id":"request-1","version":"v1"}))); result=adapter.publish(request()); assert result["status"]=="published" and result["external_request_id"]=="request-1" and result["target_version"]=="v1"
def test_adapter_maps_retryable_and_invalid_responses():
    assert GitLabAdapter(Transport(TransportResponse(503,{"message":"busy"}))).publish(request())["retryable"] is True
    assert GitLabAdapter(Transport(TransportResponse(201,{}))).publish(request())["error_code"] == "PROVIDER_RESPONSE_INVALID"
