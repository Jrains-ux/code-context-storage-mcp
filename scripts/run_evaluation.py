import argparse, json, sys
from pathlib import Path
from code_context_storage_mcp.evaluation.contracts import EvaluationRequest
from code_context_storage_mcp.evaluation.runner import run_evaluation
from code_context_storage_mcp.store import Store

class JsonClient:
    def __init__(self, payload): self.payload=payload
    def call(self, tool_name, arguments):
        return self.payload.get(tool_name, self.payload.get("default", {}))

def main(argv=None):
    parser=argparse.ArgumentParser(); parser.add_argument("--request",required=True); parser.add_argument("--thresholds",required=True); parser.add_argument("--output",required=True); parser.add_argument("--database",default=".data/context.db"); parser.add_argument("--responses")
    args=parser.parse_args(argv)
    try:
        request=EvaluationRequest(**json.loads(Path(args.request).read_text(encoding="utf-8")))
        thresholds=json.loads(Path(args.thresholds).read_text(encoding="utf-8")); responses=json.loads(Path(args.responses).read_text(encoding="utf-8")) if args.responses else {"default": {}}
        store=Store(args.database); result=run_evaluation(store,request,JsonClient(responses),thresholds, args.output)
        Path(args.output).parent.mkdir(parents=True,exist_ok=True); Path(args.output).write_text(json.dumps(result.__dict__,ensure_ascii=False,sort_keys=True,indent=2),encoding="utf-8")
        return 0 if result.status == "passed" else 1
    except Exception as exc:
        print(f"EVALUATION_ERROR: {exc}", file=sys.stderr); return 2
if __name__ == "__main__": sys.exit(main())
