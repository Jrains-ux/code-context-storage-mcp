import argparse
import json
import sys
from pathlib import Path


def read(path):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except Exception as exc:
        raise ValueError(f"cannot read {path}: {exc}")


def header(doc, label, errors):
    for key in ("run_id", "repository_id", "target_commit"):
        if not doc.get(key):
            errors.append(f"{label}: missing {key}")


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--run-manifest", required=True)
    p.add_argument("--candidates", required=True)
    p.add_argument("--concepts", required=True)
    p.add_argument("--contexts", required=True)
    p.add_argument("--mappings", required=True)
    a = p.parse_args()
    docs = {k: read(getattr(a, k.replace('-', '_'))) for k in ("run_manifest", "candidates", "concepts", "contexts", "mappings")}
    errors = []
    for label, doc in docs.items():
        header(doc, label, errors)
    identities = {(d.get("run_id"), d.get("repository_id"), d.get("target_commit")) for d in docs.values()}
    if len(identities) != 1:
        errors.append("artifacts: run_id/repository_id/target_commit are inconsistent")
    if docs["run_manifest"].get("max_retries") != 5:
        errors.append("run_manifest: max_retries must be 5")
    scope_ids = {x.get("scope_id") for x in docs["concepts"].get("scopes", [])}
    domain_ids = {x.get("domain_id") for x in docs["concepts"].get("domains", [])}
    concept_ids = {x.get("concept_id") for x in docs["concepts"].get("concepts", [])}
    context_ids = {x.get("context_id") for x in docs["contexts"].get("contexts", [])}
    for item in docs["contexts"].get("contexts", []):
        if item.get("concept_id") not in concept_ids:
            errors.append(f"contexts: unknown concept {item.get('concept_id')}")
    for item in docs["mappings"].get("mappings", []):
        mid = item.get("mapping_id", "<missing>")
        for key, values in (("scope_id", scope_ids), ("domain_id", domain_ids), ("concept_id", concept_ids), ("context_id", context_ids)):
            if item.get(key) not in values:
                errors.append(f"mappings: {mid} unknown {key}")
        if item.get("document_type") not in {"flow", "capability", "rule", "integration"}:
            errors.append(f"mappings: {mid} invalid document_type")
        if not item.get("steps") or not item.get("evidence_refs"):
            errors.append(f"mappings: {mid} requires steps and evidence_refs")
        if item.get("source") != "ai_inferred" or item.get("status") != "candidate":
            errors.append(f"mappings: {mid} must be ai_inferred candidate")
        for step in item.get("steps", []):
            if not step.get("step_id") or not step.get("node_ids") or not step.get("evidence_refs"):
                errors.append(f"mappings: {mid} invalid step")
    if errors:
        print("\n".join(errors))
        return 1
    print("business-mining artifacts valid")
    return 0


if __name__ == "__main__":
    sys.exit(main())
