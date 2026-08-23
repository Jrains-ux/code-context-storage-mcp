import json
import os
import subprocess
import sys
from pathlib import Path
from tests.test_business_tools import payload


def test_business_tools_against_real_server(tmp_path):
    env={**os.environ,"PYTHONPATH":str(Path(__file__).parents[1]/"src")}
    process=subprocess.Popen([sys.executable,"-m","code_context_storage_mcp.server","--database",str(tmp_path/"business.db")],stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True,env=env)
    process.stdin.write(json.dumps({"jsonrpc":"2.0","id":"init","method":"initialize","params":{"protocolVersion":"2025-03-26","capabilities":{},"clientInfo":{"name":"test","version":"1"}}})+"\n")
    process.stdin.flush(); json.loads(process.stdout.readline())
    process.stdin.write(json.dumps({"jsonrpc":"2.0","method":"notifications/initialized","params":{}})+"\n"); process.stdin.flush()
    sequence=0
    def call(name,arguments):
        nonlocal sequence
        sequence+=1
        process.stdin.write(json.dumps({"jsonrpc":"2.0","id":sequence,"method":"tools/call","params":{"name":name,"arguments":arguments}})+"\n")
        process.stdin.flush()
        response=json.loads(process.stdout.readline())
        assert "error" not in response, response
        return json.loads(response["result"]["content"][0]["text"])
    try:
        context,evidence,node,edge,directory,contexts,mapping,coverage=payload()
        assert call("code_facts_commit",{"context":context,"nodes":[node],"evidence":[evidence]})["committed"]
        assert call("edge_batch_upsert",{"context":context,"edges":[edge]})["committed"]
        assert call("business_candidates_validate",{"context":context,"candidates":[]})["valid"]
        assert call("business_directory_batch_upsert",{"context":context,**directory,"idempotency_key":"directory"})["committed"]
        assert call("business_contexts_batch_upsert",{"context":context,"contexts":contexts,"idempotency_key":"contexts"})["committed"]
        assert call("business_mappings_batch_upsert",{"context":context,"mappings":[mapping],"idempotency_key":"mapping"})["committed"]
        assert call("business_coverage_record",{"context":context,"coverage":coverage,"idempotency_key":"coverage"})["status"]=="recorded"
    finally:
        process.stdin.close(); process.terminate(); process.wait(timeout=5)
