#!/usr/bin/env python3
"""Merge one AI result into its edge plan after enforcing total per-node coverage."""
from __future__ import annotations

import argparse
import json
import os
import tempfile
from pathlib import Path


TERMINAL = {"analyzed_with_edges", "analyzed_no_edge", "unresolved"}


def write_json(path: Path, value: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temporary = tempfile.mkstemp(prefix=path.name + ".", suffix=".tmp", dir=path.parent, text=True)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as stream:
            json.dump(value, stream, indent=2)
            stream.write("\n")
        os.replace(temporary, path)
    except Exception:
        if os.path.exists(temporary):
            os.unlink(temporary)
        raise


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--edge-plan", required=True, type=Path)
    parser.add_argument("--ai-result", required=True, type=Path)
    parser.add_argument("--edges-output", required=True, type=Path)
    parser.add_argument("--semantics-output", required=True, type=Path)
    args = parser.parse_args()
    plan = json.loads(args.edge_plan.read_text(encoding="utf-8"))
    result = json.loads(args.ai_result.read_text(encoding="utf-8"))
    expected = {unit.get("source_node_id") for unit in plan.get("analysis_units", [])}
    actual_units = result.get("analysis_units")
    if not isinstance(actual_units, list):
        raise SystemExit("AI result must contain analysis_units array")
    actual = {unit.get("source_node_id") for unit in actual_units}
    if None in actual or expected != actual or len(actual) != len(actual_units):
        raise SystemExit("AI result must have exactly one analysis unit for every planned node")
    by_node = {unit["source_node_id"]: unit for unit in actual_units}
    for node_id, unit in by_node.items():
        if unit.get("status") not in TERMINAL:
            raise SystemExit(f"AI result has non-terminal status for {node_id}")
        if unit["status"] == "unresolved" and not unit.get("unresolved_reason"):
            raise SystemExit(f"unresolved analysis unit needs unresolved_reason for {node_id}")
    edges = result.get("edges", [])
    semantics = result.get("node_semantics", [])
    if not isinstance(edges, list) or not isinstance(semantics, list):
        raise SystemExit("AI result edges and node_semantics must be arrays")
    edge_sources = {edge.get("from_node_id") for edge in edges}
    for node_id, unit in by_node.items():
        if unit["status"] == "analyzed_with_edges" and node_id not in edge_sources:
            raise SystemExit(f"analyzed_with_edges has no edge for {node_id}")
    plan["analysis_units"] = [by_node[unit["source_node_id"]] for unit in plan.get("analysis_units", [])]
    write_json(args.edge_plan, plan)
    write_json(args.edges_output, edges)
    write_json(args.semantics_output, semantics)
    print(f"Applied AI result: {len(actual_units)} units, {len(edges)} edges, {len(semantics)} semantics.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
