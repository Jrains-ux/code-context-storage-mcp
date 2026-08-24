"""Small deterministic parser adapter. It never touches storage or MCP."""
from __future__ import annotations

import hashlib
import re


class ArtifactParser:
    def parse(self, root, files, repository_id, source_revision):
        nodes, edges, semantics, evidence = [], [], [], []
        by_name = {}
        for item in files:
            path = item["path"]
            if not path.lower().endswith((".java", ".xml", ".yml", ".yaml", ".properties")):
                continue
            full = root / path
            try:
                text = full.read_text(encoding="utf-8")
            except UnicodeDecodeError:
                text = full.read_text(encoding="utf-8", errors="replace")
            lines = text.splitlines() or [""]
            lang = "java" if path.endswith(".java") else ("xml" if path.endswith(".xml") else "config")
            declarations = []
            if lang == "java":
                class_match = re.search(r"\b(class|interface|enum)\s+(\w+)", text)
                owner = class_match.group(2) if class_match else path.rsplit("/", 1)[-1].split(".")[0]
                for match in re.finditer(r"\b(?:public|private|protected|static|final|abstract|\s)+[\w<>\[\], ?]+\s+(\w+)\s*\([^;{}]*\)\s*\{", text):
                    name = match.group(1)
                    line = text.count("\n", 0, match.start()) + 1
                    declarations.append((name, line, owner))
                if not declarations:
                    declarations.append((owner, 1, owner))
            else:
                declarations.append((path.rsplit("/", 1)[-1], 1, path))
            for name, line, owner in declarations:
                qualified = f"{path}:{owner}#{name}" if lang == "java" else f"{path}:{name}"
                kind = "Behavior" if lang == "java" else "Integration"
                # A symbol identity must survive a content revision.  The
                # revision belongs to the artifact envelope, not to the
                # logical node identity.
                node_id = "node-" + hashlib.sha256((repository_id + "\0" + lang + "\0" + qualified + "\0" + kind).encode()).hexdigest()[:32]
                evidence_id = "evidence-" + hashlib.sha256((source_revision + "\0" + path + "\0" + str(line)).encode()).hexdigest()[:20]
                payload = ({"declaring_type": owner, "parameter_types": [], "return_type": "unknown"}
                           if lang == "java" else {"integration_kind": "configuration", "protocol": lang})
                node = {"node_id": node_id, "repository_id": repository_id, "source_revision": source_revision, "target_commit": source_revision,
                        "kind": kind, "sub_kind": "method" if lang == "java" else "resource",
                        "name": name, "qualified_name": qualified, "signature": name + "()" if lang == "java" else qualified,
                        "file_path": path, "start_line": line, "end_line": max(line, min(len(lines), line + 1)),
                        "language": lang, "payload": payload, "evidence_refs": [evidence_id]}
                nodes.append(node); by_name[name] = node
                snippet = "\n".join(lines[line - 1:max(line, min(len(lines), line + 1))])
                source_hash = hashlib.sha256(full.read_bytes()).hexdigest()
                snippet_hash = hashlib.sha256(snippet.encode("utf-8")).hexdigest()
                evidence.append({"evidence_id": evidence_id, "repository_id": repository_id,
                    "evidence_type": "source_range" if lang != "xml" else "config_range", "file_path": path,
                    "start_line": line, "end_line": max(line, min(len(lines), line + 1)),
                    "source_revision": source_revision, "source_hash": "sha256:" + source_hash,
                    "snippet_hash": "sha256:" + snippet_hash, "snippet": snippet,
                    "location": f"{path}:{line}-{max(line, min(len(lines), line + 1))}",
                    "ref_type": "node", "ref_id": node_id,
                    "extractor": "deterministic-parser-v1"})
                semantics.append({"semantic_id": "semantic-" + node_id[5:], "node_id": node_id,
                    "repository_id": repository_id, "source_revision": source_revision, "target_commit": source_revision,
                    "summary": f"{qualified} parsed from source", "business_terms": [{"term": name, "normalized_term": name.lower()}],
                    "semantic_source": "parser", "evidence_refs": [evidence_id], "status": "candidate"})
        behavior = [n for n in nodes if n["kind"] == "Behavior"]
        for left, right in zip(behavior, behavior[1:]):
            location = f"{left['file_path']}:{left['start_line']}"
            edge_id = "edge-" + hashlib.sha256((repository_id + "\0" + left["node_id"] + "\0calls\0" + right["node_id"] + "\0" + location).encode()).hexdigest()[:32]
            edges.append({"edge_id": edge_id, "repository_id": repository_id, "source_revision": source_revision, "target_commit": source_revision,
                "from_node_id": left["node_id"], "to_node_id": right["node_id"], "edge_type": "calls", "relation_type": "calls", "direction": "outgoing",
                "semantics": {"summary": "deterministic parser relation", "interaction_role": "call", "impact": "local"},
                "evidence_level": "static", "is_heuristic": False, "evidence_refs": left["evidence_refs"],
                "call_sites": [{"file_path": left["file_path"], "line": left["start_line"]}]})
        return {"nodes": nodes, "edges": edges, "node_semantics": semantics, "evidence": evidence}
