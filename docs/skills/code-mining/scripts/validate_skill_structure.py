#!/usr/bin/env python3
from pathlib import Path
import sys
def main():
 root=Path(__file__).parent.parent; required=['SKILL.md','function/mine-module.md','templates/task-manifest.json','templates/task-plan.json','templates/node-analysis.json','templates/process-log.md','templates/edge-analysis-plan.json','templates/ai-analysis-result.json','references/node-schema-contract.md','references/semantic-contract.md','references/edge-contract.md','references/mcp-tool-contract.md','scripts/validate_artifacts.py','scripts/validate_node_analysis.py','scripts/initialize_module_manifest.py','scripts/create_task_manifests.py','scripts/create_edge_analysis_plan.py','scripts/apply_ai_analysis_result.py','scripts/update_task_result.py','scripts/select_retryable_files.py','scripts/validate_extraction_result.py','scripts/mcp_commit_adapter.py','scripts/write_coverage_report.py']
 missing=[x for x in required if not (root/x).is_file()]
 if missing: print('\n'.join('ERROR: Missing '+x for x in missing),file=sys.stderr);return 1
 print('Code Mining skill structure validation passed.');return 0
if __name__=='__main__': raise SystemExit(main())

