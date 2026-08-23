import argparse, json
import sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tests"))
from fixtures.phase_0_4_fixture import build_fixture, phase_statuses, COMMIT

def main(argv=None):
    parser=argparse.ArgumentParser(); parser.add_argument("--output",required=True); args=parser.parse_args(argv)
    output=Path(args.output); output.parent.mkdir(parents=True,exist_ok=True)
    report={"context":build_fixture().context,"phases":phase_statuses(False),"evaluation_request":{"repository_id":"fixture-repo","target_commit":COMMIT,"snapshot_id":"fixture-snapshot","tool_version":"tool-1","config_version":"config-1","golden_set_version":"golden-1","samples":[{"sample_id":"s1","query":"find entry","expected_node_ids":["n-1"]}]},"thresholds":{"accuracy":0.8}}
    output.write_text(json.dumps(report,indent=2,sort_keys=True),encoding="utf-8")
    output.with_name("evaluation-request.json").write_text(json.dumps(report["evaluation_request"],indent=2),encoding="utf-8")
    output.with_name("thresholds.json").write_text(json.dumps(report["thresholds"],indent=2),encoding="utf-8")
    print(json.dumps(report,indent=2)); return 0
if __name__ == "__main__": raise SystemExit(main())
