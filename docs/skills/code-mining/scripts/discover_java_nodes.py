#!/usr/bin/env python3
"""Discover Java declaration nodes from a module Manifest and executable node rules.

The parser intentionally handles declaration-level Java facts only. Unsupported rule
selectors are reported as uncovered instead of being silently ignored.
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from collections import defaultdict
from pathlib import Path

try:
    from tree_sitter import Language, Parser
    import tree_sitter_java
except ImportError as exc:
    raise SystemExit("Missing Java AST dependency. Run: python -m pip install tree-sitter tree-sitter-java") from exc

TYPE_RE = re.compile(r"\b(class|interface|enum|record)\s+([A-Za-z_$][\w$]*)")
METHOD_RE = re.compile(r"(?:public|protected|private|static|final|abstract|synchronized|native|\s)+([\w.$<>?, \[\]]+)\s+([A-Za-z_$][\w$]*)\s*\(([^)]*)\)\s*(?:throws [^{]+)?\{")
FIELD_RE = re.compile(r"(?:public|protected|private|static|final|transient|volatile|\s)+([\w.$<>?, \[\]]+)\s+([A-Za-z_$][\w$]*)\s*(?:=|;)")
PACKAGE_RE = re.compile(r"^\s*package\s+([\w.]+)\s*;")
ANNOTATION_RE = re.compile(r"^\s*@([\w.]+)")
SUPPORTED_AST = {"class_declaration", "interface_declaration", "enum_declaration", "record_declaration", "method_declaration", "constructor_declaration", "field_declaration"}


def git_show(repo: str, commit: str, path: str) -> str:
    result = subprocess.run(["git", "-C", repo, "show", f"{commit}:{path}"], text=True, capture_output=True, encoding="utf-8")
    if result.returncode:
        raise RuntimeError(result.stderr.strip() or f"git show failed for {path}")
    return result.stdout


def declarations(text: str) -> list[dict]:
    source = text.encode("utf-8")
    root = Parser(Language(tree_sitter_java.language())).parse(source).root_node
    if root.has_error:
        raise RuntimeError("Tree-sitter reported a Java syntax error")
    package = ""
    for item in root.children:
        if item.type == "package_declaration":
            package = source[item.start_byte:item.end_byte].decode().replace("package", "").replace(";", "").strip()
    result: list[dict] = []
    def visit(node, enclosing: str = ""):
        type_map = {"class_declaration":"class_declaration","interface_declaration":"interface_declaration","enum_declaration":"enum_declaration","record_declaration":"record_declaration","method_declaration":"method_declaration","constructor_declaration":"constructor_declaration","field_declaration":"field_declaration"}
        next_enclosing = enclosing
        if node.type in type_map:
            name_node = node.child_by_field_name("name")
            if node.type == "field_declaration" and name_node is None:
                declarator = next((item for item in node.children if item.type == "variable_declarator"), None)
                name_node = declarator.child_by_field_name("name") if declarator else None
            name = source[name_node.start_byte:name_node.end_byte].decode() if name_node else "<init>"
            if node.type.endswith("type_declaration") or node.type in {"class_declaration","interface_declaration","enum_declaration","record_declaration"}:
                qualified = f"{package}.{name}" if package else name; next_enclosing = qualified
            else: qualified = f"{enclosing}#{name}"
            signature = None
            modifiers = [source[c.start_byte:c.end_byte].decode() for c in node.children if c.type in {"modifiers", "modifier"}]
            annotations = re.findall(r"@(?:[\w.]+)", " ".join(modifiers))
            annotations = [name.rsplit(".", 1)[-1][1:] for name in annotations]
            payload = {"annotations": annotations, "modifiers": modifiers}
            if node.type in {"class_declaration","interface_declaration","enum_declaration","record_declaration"}:
                payload.update({"declaring_type":qualified,"parameter_types":[],"return_type":"void"})
            if node.type in {"method_declaration","constructor_declaration"}:
                parameters = node.child_by_field_name("parameters"); types=[]
                if parameters:
                    for p in parameters.children:
                        t = p.child_by_field_name("type")
                        if t: types.append(source[t.start_byte:t.end_byte].decode())
                signature = f"{enclosing}#{name}({','.join(types)})"; payload.update({"declaring_type":enclosing,"parameter_types":types,"return_type":"void" if node.type == "constructor_declaration" else (source[node.child_by_field_name('type').start_byte:node.child_by_field_name('type').end_byte].decode() if node.child_by_field_name('type') else "void")})
            result.append({"ast_type":type_map[node.type],"name":name,"qualified_name":qualified,"line":node.start_point[0]+1,"end_line":node.end_point[0]+1,"annotations":annotations,"signature":signature,"payload":payload})
        for child in node.children: visit(child, next_enclosing)
    visit(root)
    return result


def matches(rule: dict, item: dict, path: str) -> bool:
    selector = rule.get("selector", {})
    if selector.get("ast_type") != item["ast_type"]:
        return False
    required = selector.get("annotation_any", [])
    if required and not (set(required) & set(item["annotations"])):
        return False
    modifiers = selector.get("modifier_any", [])
    if modifiers and not any(value in " ".join(item["payload"].get("modifiers", [])) for value in modifiers):
        return False
    suffixes = selector.get("name_suffix_any", [])
    if suffixes and not any(item["name"].endswith(value) for value in suffixes):
        return False
    globs = selector.get("file_name_glob_any", [])
    if globs and not any(Path(path).match(pattern) for pattern in globs):
        return False
    return True


def payload_for_rule(rule: dict, item: dict) -> dict | None:
    payload = dict(item["payload"])
    for key, value in rule.get("payload_mapping", {}).items():
        if isinstance(value, str) and value.startswith("$ast."):
            field = value[5:]
            source = item.get(field, item["payload"].get(field))
            if source is None:
                return None
            payload[key] = source
        else:
            payload[key] = value
    required = {"Contract":{"contract_kind","protocol","operation"},"Trigger":{"trigger_kind"},"Behavior":{"declaring_type","parameter_types","return_type"},"Data":{"data_kind"},"State":{"state_kind","values"},"Integration":{"integration_kind","protocol"}}[rule["kind"]]
    return payload if required <= set(payload) else None


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--module-manifest", required=True, type=Path)
    parser.add_argument("--task-manifest", type=Path)
    parser.add_argument("--rules-file", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    manifest = json.loads(args.module_manifest.read_text(encoding="utf-8-sig")); rules_doc = json.loads(args.rules_file.read_text(encoding="utf-8-sig"))
    repo, commit = manifest["repository_path"], manifest["target_commit"]
    if rules_doc.get("target_commit") != commit:
        print("ERROR: Rules target_commit does not match module Manifest.", file=sys.stderr); return 1
    rules = [r for r in rules_doc.get("rules", []) if r.get("enabled") and r.get("language") == "java"]
    task_paths = None
    if args.task_manifest:
        task = json.loads(args.task_manifest.read_text(encoding="utf-8"))
        if task.get("module_id") != manifest.get("module_id"):
            raise SystemExit("Task module_id does not match module Manifest")
        task_paths = {item["path"] for item in task.get("files", [])}
    unsupported = [r["rule_id"] for r in rules if r.get("selector", {}).get("ast_type") not in SUPPORTED_AST]
    nodes, evidence, coverage, failures = [], [], [], []
    repo_id = manifest.get("repository_id")
    if not isinstance(repo_id, str) or not repo_id.strip():
        raise SystemExit("module Manifest must include a stable repository_id")
    for file in manifest.get("files", []):
        if task_paths is not None and file.get("path") not in task_paths:
            continue
        if file.get("language") != "java": continue
        path = file["path"]
        try: items = declarations(git_show(repo, commit, path))
        except Exception as exc: failures.append({"path": path, "reason": str(exc)}); continue
        counts = defaultdict(lambda: defaultdict(int))
        for rule in rules:
            if rule["rule_id"] in unsupported:
                failures.append({"path": path, "rule_id": rule["rule_id"], "reason": "unsupported AST selector"})
                continue
            for item in items:
                if not matches(rule, item, path): continue
                counts[rule["rule_id"]]["matched"] += 1
                payload = payload_for_rule(rule, item)
                if payload is None:
                    counts[rule["rule_id"]]["uncovered"] += 1
                    continue
                key = item["signature"] or item["qualified_name"]
                node_id = f"node:{repo_id}:{rule['kind']}:{rule['node_type']}:{key}"
                if any(n["node_id"] == node_id for n in nodes): counts[rule["rule_id"]]["deduplicated"] += 1; continue
                evidence_id = f"evidence:{repo_id}:{path}:{item['line']}-{item['end_line']}"
                evidence.append({"evidence_id": evidence_id, "file_path": path, "start_line": item["line"], "end_line": item["end_line"], "target_commit": commit})
                nodes.append({"node_id": node_id, "repository_id": repo_id, "kind": rule["kind"], "sub_kind": rule["node_type"], "name": item["name"], "qualified_name": item["qualified_name"], "signature": item["signature"], "file_path": path, "start_line": item["line"], "end_line": item["end_line"], "language": "java", "payload": payload, "evidence_refs": [evidence_id], "status": "active", "stale": False, "stale_reason": None})
                counts[rule["rule_id"]]["created"] += 1
        for rule in rules:
            c = counts[rule["rule_id"]]; coverage.append({"path": path, "rule_id": rule["rule_id"], "matched": c["matched"], "created": c["created"], "deduplicated": c["deduplicated"], "uncovered": c["uncovered"]})
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps({"module_id": manifest["module_id"], "target_commit": commit, "nodes": nodes, "evidence": evidence, "coverage": coverage, "failures": failures}, indent=2) + "\n", encoding="utf-8")
    print(f"Node discovery wrote {args.output}: {len(nodes)} nodes, {len(failures)} failures.")
    return 0 if not failures else 1
if __name__ == "__main__": raise SystemExit(main())
