#!/usr/bin/env python3
"""Write module coverage JSON and Markdown from extraction and AI results."""
import argparse
import json
from pathlib import Path

def main():
    p = argparse.ArgumentParser()
    p.add_argument('--extraction', required=True, type=Path)
    p.add_argument('--edge-plan', required=True, type=Path)
    p.add_argument('--semantics', type=Path)
    p.add_argument('--fts', type=Path)
    p.add_argument('--output-dir', required=True, type=Path)
    a = p.parse_args()
    x = json.loads(a.extraction.read_text(encoding='utf-8'))
    e = json.loads(a.edge_plan.read_text(encoding='utf-8'))
    ss = json.loads(a.semantics.read_text(encoding='utf-8')) if a.semantics else []
    fts = json.loads(a.fts.read_text(encoding='utf-8')) if a.fts else {}
    node_ids = {n.get('node_id') for n in x.get('nodes', [])}
    semantic_node_ids = {s.get('node_id') for s in ss}
    candidate_count = sum(s.get('status') == 'candidate' for s in ss)
    indexed_count = fts.get('indexed_semantics', candidate_count if not a.fts else 0)
    units = e.get('analysis_units', [])
    unresolved = [u for u in units if u.get('status') == 'unresolved']
    report = {'module_id': x['module_id'], 'files_failed': len(x.get('failures', [])), 'failures': x.get('failures', []), 'nodes': len(x.get('nodes', [])), 'rule_coverage': x.get('coverage', []), 'edge_analysis': {'total': len(units), 'with_edges': sum(u.get('status') == 'analyzed_with_edges' for u in units), 'no_edge': sum(u.get('status') == 'analyzed_no_edge' for u in units), 'unresolved': len(unresolved), 'uncovered_items': unresolved}, 'semantic_coverage': {'total_nodes': len(node_ids), 'candidate_semantics': candidate_count, 'candidate_created': len(node_ids & semantic_node_ids), 'missing_node_ids': sorted(node_ids - semantic_node_ids)}, 'semantic_fts_coverage': {'candidate_semantics': candidate_count, 'indexed_semantics': indexed_count, 'unindexed_semantics': max(0, candidate_count - indexed_count)}}
    a.output_dir.mkdir(parents=True, exist_ok=True)
    (a.output_dir / 'coverage-report.json').write_text(json.dumps(report, indent=2) + '\n', encoding='utf-8')
    (a.output_dir / 'coverage-report.md').write_text(f"# Code Mining Coverage\n\nNodes: {report['nodes']}\n\nFailed files: {report['files_failed']}\n\nCandidate semantics: {report['semantic_coverage']['candidate_created']}/{report['semantic_coverage']['total_nodes']}\n\nSemantic FTS: {indexed_count}/{candidate_count}\n\nUnresolved relation units: {report['edge_analysis']['unresolved']}\n", encoding='utf-8')
    return 0

if __name__ == '__main__':
    raise SystemExit(main())
