from code_context_storage_mcp.store import Store
from code_context_storage_mcp.evaluation.contracts import EvaluationRequest
from code_context_storage_mcp.evaluation.runner import run_evaluation

class Client:
    def call(self,name,args): return {"node_ids":["n1"],"target_commit":args["target_commit"]}
def test_runner_uses_mcp_client_and_persists_result(tmp_path):
    store=Store(tmp_path/"db"); request=EvaluationRequest("repo","a"*40,"snapshot-1","tool","config","golden",[{"sample_id":"s1","query":"find","expected_node_ids":["n1"]}]); result=run_evaluation(store,request,Client(),{"accuracy":.8}); assert result.status=="passed" and store.get_evaluation_run(result.evaluation_run_id)["samples"]
