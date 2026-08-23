import json
from dataclasses import dataclass
from .contracts import TransportResponse

class Transport:
    def request(self, method: str, url: str, headers: dict, body: bytes) -> TransportResponse: raise NotImplementedError

class _Adapter:
    target_type=""
    def __init__(self, transport): self.transport=transport
    def publish(self, request):
        response=self.transport.request("POST", request.target_ref, {"content-type":"application/json"}, json.dumps({"content":request.content,"source_version":request.source_version}).encode())
        body=response.body if isinstance(response.body,dict) else {}
        if response.status_code in (200,201,202):
            external=body.get("external_request_id") or body.get("request_id")
            version=body.get("target_version") or body.get("version")
            if not external: return {"status":"failed","retryable":False,"error_code":"PROVIDER_RESPONSE_INVALID","error_message":"provider response lacks external request id"}
            return {"status":"published","retryable":False,"external_request_id":external,"target_version":version}
        retryable=500 <= response.status_code <= 599 or response.status_code == 429
        return {"status":"failed","retryable":retryable,"error_code":body.get("code","PROVIDER_REQUEST_FAILED"),"error_message":body.get("message",f"provider returned {response.status_code}")}

class GitLabAdapter(_Adapter): target_type="gitlab"
class FeishuWikiAdapter(_Adapter): target_type="feishu_wiki"
class RagflowAdapter(_Adapter): target_type="ragflow"
