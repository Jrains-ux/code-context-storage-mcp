import argparse
import json
import sys
from pathlib import Path


MAPPING_REQUIRED = {
    "mapping_id", "biz_id", "scope_id", "domain_id", "concept_id", "context_id",
    "document_type", "title", "requirement", "summary", "preconditions", "trigger",
    "steps", "state_changes", "data_changes", "side_effects", "nodes", "edges",
    "evidence_refs", "status", "source", "confidence", "confirmed_by", "created_at",
    "updated_at", "stale_reason",
}
DOCUMENT_TYPES = {"flow", "capability", "rule", "integration"}


def read(path):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except Exception as exc:
        raise ValueError(f"cannot read {path}: {exc}")


def header(doc, label, errors):
    for key in ("run_id", "repository_id", "target_commit"):
        if not doc.get(key):
            errors.append(f"{label}: missing {key}")


def evidence_refs(value):
    if isinstance(value, dict):
        refs = set(value.get("evidence_refs", []))
        for nested in value.values():
            refs.update(evidence_refs(nested))
        return refs
    if isinstance(value, list):
        return set().union(*(evidence_refs(item) for item in value)) if value else set()
    return set()


def validate_source_reads(plan, investigations, identity, errors):
    header(plan, "source_read_plan", errors)
    if (plan.get("run_id"), plan.get("repository_id"), plan.get("target_commit")) != identity:
        errors.append("source_read_plan: run_id/repository_id/target_commit are inconsistent")
    by_id = {}
    for investigation in investigations:
        header(investigation, "source_investigation", errors)
        investigation_id = investigation.get("investigation_id")
        if not investigation_id:
            errors.append("source_investigation: missing investigation_id")
            continue
        if investigation_id in by_id:
            errors.append(f"source_investigation: duplicate investigation_id {investigation_id}")
        by_id[investigation_id] = investigation
        if (investigation.get("run_id"), investigation.get("repository_id"), investigation.get("target_commit")) != identity:
            errors.append(f"source_investigation: {investigation_id} has inconsistent identity")
        expected = f"git show {identity[2]}:{investigation.get('file_path', '')}"
        if investigation.get("source_read_command") != expected:
            errors.append(f"source_investigation: {investigation_id} source read must use git show")
        if investigation.get("read_status") != "completed" or not investigation.get("read_at"):
            errors.append(f"source_investigation: {investigation_id} is not completed")

    planned = {}
    for item in plan.get("files", []):
        path = item.get("file_path")
        if not path or path in planned:
            errors.append("source_read_plan: file_path must be unique and non-empty")
            continue
        planned[path] = item
        investigation_id = item.get("investigation_id")
        if item.get("read_status") != "completed" or not item.get("read_at"):
            errors.append(f"source_read_plan: unread file {path}")
        if not investigation_id or investigation_id not in by_id:
            errors.append(f"source_read_plan: missing investigation for {path}")
            continue
        investigation = by_id[investigation_id]
        if investigation.get("file_path") != path:
            errors.append(f"source_read_plan: investigation file mismatch for {path}")
    return planned, by_id


def validate_mapping(mapping, scope_ids, domain_ids, concept_ids, context_ids, planned, investigations, errors):
    mapping_id = mapping.get("mapping_id", "<missing>")
    missing = MAPPING_REQUIRED - set(mapping)
    if missing:
        errors.append(f"mappings: {mapping_id} missing fields: {', '.join(sorted(missing))}")
    for key, values in (("scope_id", scope_ids), ("domain_id", domain_ids), ("concept_id", concept_ids), ("context_id", context_ids)):
        if mapping.get(key) not in values:
            errors.append(f"mappings: {mapping_id} unknown {key}")
    if mapping.get("document_type") not in DOCUMENT_TYPES:
        errors.append(f"mappings: {mapping_id} invalid document_type")
    if mapping.get("status") != "candidate" or mapping.get("source") != "ai_inferred":
        errors.append(f"mappings: {mapping_id} must be ai_inferred candidate")
    if mapping.get("status") == "stale" and not mapping.get("stale_reason"):
        errors.append(f"mappings: {mapping_id} stale_reason required")
    if not mapping.get("steps") or not mapping.get("evidence_refs"):
        errors.append(f"mappings: {mapping_id} requires steps and evidence_refs")
        return

    step_ids = set()
    node_index = {}
    edge_index = {}
    mapping_evidence = set(mapping.get("evidence_refs", []))
    for expected_order, step in enumerate(mapping["steps"], start=1):
        step_id = step.get("step_id")
        if not step_id or step_id in step_ids:
            errors.append(f"mappings: {mapping_id} duplicate or missing step_id")
        step_ids.add(step_id)
        if step.get("order") != expected_order:
            errors.append(f"mappings: {mapping_id} step order must be contiguous")
        if not step.get("node_ids") or not step.get("evidence_refs"):
            errors.append(f"mappings: {mapping_id} invalid step {step_id}")
        if not set(step.get("evidence_refs", [])) <= mapping_evidence:
            errors.append(f"mappings: {mapping_id} step {step_id} evidence is not in mapping closure")
        refs = step.get("source_read_refs", [])
        if not refs:
            errors.append(f"mappings: {mapping_id} step {step_id} requires source_read_refs")
        for reference in refs:
            investigation = investigations.get(reference)
            if not investigation:
                errors.append(f"mappings: {mapping_id} unknown source investigation {reference}")
            elif investigation.get("read_status") != "completed" or investigation.get("file_path") not in planned:
                errors.append(f"mappings: {mapping_id} step {step_id} lacks completed source read")
        for node_id in step.get("node_ids", []):
            node_index.setdefault(node_id, set()).add(step_id)
        for edge_id in step.get("edge_ids", []):
            edge_index.setdefault(edge_id, set()).add(step_id)
    for step in mapping["steps"]:
        unknown = set(step.get("depends_on", [])) - step_ids
        if unknown:
            errors.append(f"mappings: {mapping_id} step {step.get('step_id')} has unknown dependency")

    actual_nodes = {item.get("node_id"): set(item.get("step_ids", [])) for item in mapping.get("nodes", [])}
    actual_edges = {item.get("edge_id"): set(item.get("step_ids", [])) for item in mapping.get("edges", [])}
    if actual_nodes != node_index:
        errors.append(f"mappings: {mapping_id} derived node index does not match steps")
    if actual_edges != edge_index:
        errors.append(f"mappings: {mapping_id} derived edge index does not match steps")
    for section in ("preconditions", "trigger", "state_changes", "data_changes", "side_effects"):
        if not evidence_refs(mapping.get(section)) <= mapping_evidence:
            errors.append(f"mappings: {mapping_id} {section} evidence is not in mapping closure")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--run-manifest", required=True)
    parser.add_argument("--candidates", required=True)
    parser.add_argument("--concepts", required=True)
    parser.add_argument("--contexts", required=True)
    parser.add_argument("--mappings", required=True)
    parser.add_argument("--source-read-plan", required=True)
    parser.add_argument("--investigations", required=True, nargs="+")
    args = parser.parse_args()
    docs = {
        "run_manifest": read(args.run_manifest), "candidates": read(args.candidates), "concepts": read(args.concepts),
        "contexts": read(args.contexts), "mappings": read(args.mappings),
    }
    errors = []
    for label, doc in docs.items():
        header(doc, label, errors)
    identity_values = {(doc.get("run_id"), doc.get("repository_id"), doc.get("target_commit")) for doc in docs.values()}
    if len(identity_values) != 1:
        errors.append("artifacts: run_id/repository_id/target_commit are inconsistent")
    identity = next(iter(identity_values))
    if docs["run_manifest"].get("max_retries") != 5:
        errors.append("run_manifest: max_retries must be 5")
    if docs["run_manifest"].get("max_active_agents") != 1:
        errors.append("run_manifest: max_active_agents must be 1")
    planned, investigations = validate_source_reads(read(args.source_read_plan), [read(path) for path in args.investigations], identity, errors)
    scope_ids = {item.get("scope_id") for item in docs["concepts"].get("scopes", [])}
    domain_ids = {item.get("domain_id") for item in docs["concepts"].get("domains", [])}
    concept_ids = {item.get("concept_id") for item in docs["concepts"].get("concepts", [])}
    context_ids = {item.get("context_id") for item in docs["contexts"].get("contexts", [])}
    for item in docs["contexts"].get("contexts", []):
        if item.get("concept_id") not in concept_ids:
            errors.append(f"contexts: unknown concept {item.get('concept_id')}")
    for mapping in docs["mappings"].get("mappings", []):
        validate_mapping(mapping, scope_ids, domain_ids, concept_ids, context_ids, planned, investigations, errors)
    if errors:
        print("\n".join(errors))
        return 1
    print("business-mining artifacts valid")
    return 0


if __name__ == "__main__":
    sys.exit(main())
