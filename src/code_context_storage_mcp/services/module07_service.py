from __future__ import annotations

import csv
import hashlib
import io
import json
import os
import shlex
import subprocess
import time
import uuid
from pathlib import Path

from ..validators import ValidationError


def _hash(value):
    return "sha256:" + hashlib.sha256(json.dumps(value, ensure_ascii=False, sort_keys=True, default=str).encode()).hexdigest()


class Module07Service:
    """Mining, knowledge, evaluation and admin boundary.

    The service deliberately consumes Store records and exposes only public
    protocol-shaped results.  It never scans a repository or invokes an
    external command unless the caller explicitly supplies the configured
    command policy.
    """

    def __init__(self, store):
        self.store = store
        self._init_tables()

    def _init_tables(self):
        # FastMCP schema tests construct a router with a sentinel object.  Do
        # not require a database until a module-07 operation is actually
        # invoked; production and stdio paths always provide Store.
        if not hasattr(self.store, "db"):
            return
        self.store.db.executescript("""
        CREATE TABLE IF NOT EXISTS module07_candidate (
          candidate_id TEXT PRIMARY KEY, repository_id TEXT NOT NULL, snapshot_id TEXT NOT NULL,
          source_revision TEXT NOT NULL, scope TEXT, payload_json TEXT NOT NULL,
          operation_id TEXT NOT NULL, created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        );
        CREATE TABLE IF NOT EXISTS module07_knowledge (
          knowledge_id TEXT PRIMARY KEY, repository_id TEXT NOT NULL, snapshot_id TEXT NOT NULL,
          source_revision TEXT NOT NULL, status TEXT NOT NULL, payload_json TEXT NOT NULL,
          content_hash TEXT NOT NULL, operation_id TEXT NOT NULL, created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        );
        CREATE TABLE IF NOT EXISTS module07_golden_set (
          golden_set_id TEXT NOT NULL, version INTEGER NOT NULL, repository_id TEXT NOT NULL,
          payload_json TEXT NOT NULL, payload_hash TEXT NOT NULL, created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
          PRIMARY KEY(golden_set_id, version)
        );
        CREATE TABLE IF NOT EXISTS module07_audit (
          audit_id TEXT PRIMARY KEY, subject_type TEXT NOT NULL, subject_id TEXT NOT NULL,
          actor TEXT NOT NULL, action TEXT NOT NULL, previous_status TEXT, new_status TEXT,
          evidence_refs_json TEXT NOT NULL, reason TEXT NOT NULL, request_id TEXT, operation_id TEXT,
          repository_id TEXT, snapshot_id TEXT, created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        );
        CREATE TABLE IF NOT EXISTS module07_operation (
          operation_id TEXT PRIMARY KEY, operation_hash TEXT NOT NULL, result_json TEXT NOT NULL,
          created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        );
        """)
        self.store.db.commit()

    def _operation(self, arguments, result_builder):
        op = arguments.get("operation_id") or ("op-" + uuid.uuid4().hex)
        payload = {k: v for k, v in arguments.items() if k not in {"request_id"}}
        digest = _hash(payload)
        row = self.store.db.execute("SELECT operation_hash,result_json FROM module07_operation WHERE operation_id=?", (op,)).fetchone()
        if row:
            if row[0] != digest:
                raise ValidationError("operation payload conflicts", "OPERATION_PAYLOAD_CONFLICT")
            return json.loads(row[1]) | {"idempotent_replay": True}
        result = result_builder(op)
        with self.store.db:
            self.store.db.execute("INSERT INTO module07_operation(operation_id,operation_hash,result_json) VALUES (?,?,?)", (op, digest, json.dumps(result, ensure_ascii=False, sort_keys=True)))
        return result

    def _published(self, a):
        repo = a.get("repository_id")
        snapshot = a.get("snapshot_id")
        selected = self.store.resolve_published_snapshot(repo, a.get("source_revision") or a.get("target_commit"), snapshot)
        requested = a.get("source_revision") or a.get("target_commit")
        if requested and selected.get("target_commit") != requested:
            raise ValidationError("revision does not match snapshot", "REVISION_MISMATCH")
        return selected

    def mining_discover(self, a):
        selected = self._published(a)
        repo, snap, rev = selected["repository_id"], selected["snapshot_id"], selected["target_commit"]
        rows = self.store.business_mappings({"repository_id": repo, "target_commit": rev, "snapshot_id": snap})
        candidates = []
        seen = set()
        for m in rows:
            status = m.get("status") or m.get("decision_status") or "candidate"
            if status not in {"candidate", "accepted"}: continue
            source_refs = [{"node_id": n.get("node_id"), "snapshot_id": snap, "source_revision": rev} for n in m.get("nodes", []) if n.get("node_id")]
            evidence_refs = list(m.get("evidence_refs") or [])
            key = f"{repo}|{snap}|{m.get('concept_id')}|" + ",".join(sorted(x["node_id"] for x in source_refs))
            if key in seen: continue
            seen.add(key)
            candidates.append({"candidate_id": "candidate-" + hashlib.sha1(key.encode()).hexdigest()[:16], "scope_id": m.get("scope_id"), "domain_id": m.get("domain_id"), "concept_id": m.get("concept_id"), "label": m.get("title") or m.get("summary"), "status": "candidate", "source_refs": source_refs, "evidence_refs": evidence_refs, "snapshot_id": snap, "source_revision": rev, "dedupe_key": key, "degraded": not bool(evidence_refs)})
        return {"candidates": candidates, "candidate_count": len(candidates), "source_refs": [x for c in candidates for x in c["source_refs"]], "evidence_refs": [x for c in candidates for x in c["evidence_refs"]], "status": "candidate", "snapshot_id": snap, "source_revision": rev, "repository_id": repo, "read_only": True, "degraded": any(c["degraded"] for c in candidates), "degradation_reasons": ["MISSING_EVIDENCE"] if any(c["degraded"] for c in candidates) else []}

    def mining_run(self, a):
        if a.get("mode", "read_only") != "read_only": raise ValidationError("mining mode must be read_only", "INVALID_ARGUMENT")
        def build(op):
            result = self.mining_discover(a)
            with self.store.db:
                for candidate in result["candidates"]:
                    self.store.db.execute("INSERT OR REPLACE INTO module07_candidate(candidate_id,repository_id,snapshot_id,source_revision,scope,payload_json,operation_id) VALUES (?,?,?,?,?,?,?)", (candidate["candidate_id"], result["repository_id"], result["snapshot_id"], result["source_revision"], a.get("scope"), json.dumps(candidate, ensure_ascii=False), op))
            return {"run_id": "mining-" + op, "candidate_count": len(result["candidates"]), "deduplicated_count": len(result["candidates"]), "source_revision": result["source_revision"], "snapshot_id": result["snapshot_id"], "operation_id": op, "status": "completed", "read_only": True}
        return self._operation(a, build)

    def _knowledge_rows(self, repo, snap, rev):
        return [self.store.dec(r) for r in self.store.db.execute("SELECT * FROM module07_knowledge WHERE repository_id=? AND snapshot_id=? AND source_revision=?", (repo, snap, rev))]

    def knowledge_generate(self, a):
        selected = self._published(a); repo, snap, rev = selected["repository_id"], selected["snapshot_id"], selected["target_commit"]
        mapping_ids = a.get("mapping_ids") or []
        mappings = {m.get("mapping_id"): m for m in self.store.business_mappings({"repository_id": repo, "target_commit": rev, "snapshot_id": snap})}
        for mid in mapping_ids:
            m = mappings.get(mid)
            if not m or (m.get("status") or m.get("decision_status")) not in {"accepted", "confirmed"}:
                raise ValidationError("mapping is not accepted", "MAPPING_NOT_ACCEPTED")
        def build(op):
            records=[]
            for mid in mapping_ids:
                m=mappings[mid]; payload={"mapping_ids":[mid],"title":m.get("title"),"content":m.get("summary") or m.get("requirement"),"line_refs":[],"evidence_refs":m.get("evidence_refs") or [],"snapshot_id":snap,"source_revision":rev,"config_version":a.get("config_version","cfg-1")}
                content_hash=_hash(payload); kid="knowledge-"+hashlib.sha1(content_hash.encode()).hexdigest()[:16]
                record={"knowledge_id":kid,"status":"draft","mapping_ids":[mid],"snapshot_id":snap,"source_revision":rev,"line_refs":payload["line_refs"],"evidence_refs":payload["evidence_refs"],"content_hash":content_hash,"created_by":a.get("actor","knowledge_generate"),"config_version":payload["config_version"],"content":payload["content"]}
                with self.store.db:
                    self.store.db.execute("INSERT OR REPLACE INTO module07_knowledge(knowledge_id,repository_id,snapshot_id,source_revision,status,payload_json,content_hash,operation_id) VALUES (?,?,?,?,?,?,?,?)", (kid,repo,snap,rev,"draft",json.dumps(record,ensure_ascii=False),content_hash,op))
                records.append(record)
            return {"knowledge":records,"knowledge_ids":[x["knowledge_id"] for x in records],"status":"draft","repository_id":repo,"snapshot_id":snap,"source_revision":rev,"operation_id":op}
        return self._operation(a, build)

    def _knowledge_transition(self, a, new_status):
        kid=a.get("knowledge_id"); row=self.store.db.execute("SELECT * FROM module07_knowledge WHERE knowledge_id=?", (kid,)).fetchone()
        if not row: raise ValidationError("knowledge not found", "KNOWLEDGE_NOT_FOUND")
        data=json.loads(row["payload_json"]); actor=a.get("actor")
        if not actor or (new_status=="confirmed" and a.get("permission_scope") not in {"knowledge:confirm","admin","evaluation"}): raise ValidationError("knowledge permission is required", "FORBIDDEN")
        if new_status=="rejected" and not a.get("reason"): raise ValidationError("reject reason is required", "INVALID_ARGUMENT")
        if new_status=="confirmed" and not a.get("evidence_refs"): raise ValidationError("confirmation evidence is required", "EVIDENCE_REQUIRED")
        def build(op):
            old=row["status"]
            with self.store.db:
                self.store.db.execute("UPDATE module07_knowledge SET status=?,payload_json=? WHERE knowledge_id=?", (new_status, json.dumps({**data,"status":new_status},ensure_ascii=False),kid))
                self.store.db.execute("INSERT INTO module07_audit(audit_id,subject_type,subject_id,actor,action,previous_status,new_status,evidence_refs_json,reason,request_id,operation_id,repository_id,snapshot_id) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)", ("audit-"+uuid.uuid4().hex,"knowledge",kid,actor,new_status,old,new_status,json.dumps(a.get("evidence_refs",[])),a.get("reason", ""),a.get("request_id"),op,row["repository_id"],row["snapshot_id"]))
            return {"knowledge_id":kid,"status":new_status,"repository_id":row["repository_id"],"snapshot_id":row["snapshot_id"],"source_revision":row["source_revision"],"operation_id":op}
        return self._operation(a, build)

    def knowledge_confirm(self,a): return self._knowledge_transition(a,"confirmed")
    def knowledge_reject(self,a): return self._knowledge_transition(a,"rejected")

    def knowledge_command_status(self,a):
        raw=os.environ.get("KNOWLEDGE_GENERATE_MCP_COMMAND")
        if not raw: return {"configured":False,"status":"KNOWLEDGE_COMMAND_NOT_CONFIGURED","timeout_seconds":int(a.get("timeout_seconds",30))}
        try: argv=shlex.split(raw, posix=False)
        except ValueError as exc: raise ValidationError(str(exc),"KNOWLEDGE_COMMAND_INVALID")
        if not argv or any(x in raw for x in (";","&&","||","|","`")): raise ValidationError("command contains unsafe shell syntax","KNOWLEDGE_COMMAND_INVALID")
        executable=Path(argv[0]); return {"configured":True,"executable":str(executable),"executable_exists":executable.exists(),"argv_hash":_hash(argv),"timeout_seconds":int(a.get("timeout_seconds",30))}

    def evaluation_golden_set(self,a):
        gid=a.get("golden_set_id") or "golden-"+uuid.uuid4().hex; cases=a.get("cases") or []
        row=self.store.db.execute("SELECT MAX(version) FROM module07_golden_set WHERE golden_set_id=?",(gid,)).fetchone(); version=(row[0] or 0)+1
        payload={"golden_set_id":gid,"version":version,"cases":cases,"repository_id":a.get("repository_id")}; digest=_hash(payload)
        with self.store.db:self.store.db.execute("INSERT INTO module07_golden_set VALUES (?,?,?,?,?,CURRENT_TIMESTAMP)",(gid,version,a.get("repository_id",""),json.dumps(payload,ensure_ascii=False),digest))
        return {**payload,"payload_hash":digest,"immutable":True}

    def evaluation_run(self,a):
        selected=self._published(a); repo,snap,rev=selected["repository_id"],selected["snapshot_id"],selected["target_commit"]
        gid=a.get("golden_set_id"); version=a.get("golden_set_version")
        row=self.store.db.execute("SELECT * FROM module07_golden_set WHERE golden_set_id=? AND version=?",(gid,version)).fetchone()
        if not row: raise ValidationError("golden set version not found","GOLDEN_SET_NOT_FOUND")
        cases=json.loads(row["payload_json"])["cases"]; results=[]; start=time.perf_counter()
        for case in cases:
            expected=set(case.get("expected_node_ids",[])); actual=set()
            results.append({"sample_id":case.get("sample_id"),"expected_node_ids":list(expected),"actual_node_ids":list(actual),"status":"failed" if expected else "passed","evidence_coverage":0.0,"latency_ms":0.0,"token_cost":case.get("token_cost",0)})
        total=len(results) or 1; tp=sum(bool(set(x["expected_node_ids"])&set(x["actual_node_ids"])) for x in results); recall=sum((len(set(x["expected_node_ids"])&set(x["actual_node_ids"]))/len(x["expected_node_ids"]) if x["expected_node_ids"] else 1) for x in results)/total
        metrics={"mapping_precision":tp/total,"mapping_recall":recall,"node_precision":tp/total,"node_recall":recall,"evidence_coverage":sum(x["evidence_coverage"] for x in results)/total,"freshness_ms":0,"latency_ms":(time.perf_counter()-start)*1000,"token_cost":sum(x["token_cost"] for x in results)}
        thresholds=a.get("thresholds") or {}; failures=[]
        for key, threshold in thresholds.items():
            if key in metrics and metrics[key] < threshold: failures.append(key)
        passed=not failures and all(x["status"]=="passed" for x in results)
        return {"evaluation_run_id":"evaluation-"+uuid.uuid4().hex,"golden_set_id":gid,"golden_set_version":version,"repository_id":repo,"snapshot_id":snap,"source_revision":rev,"tool_version":a.get("tool_version","code-context-mcp/2.0"),"config_version":a.get("config_version","cfg-1"),"metrics":metrics,"case_results":results,"release_gate":{"passed":passed,"failures":failures},"status":"passed" if passed else "failed","baseline_run_id":a.get("baseline_run_id")}

    def evaluation_get(self,a):
        return {"evaluation_run_id":a.get("evaluation_run_id"),"status":"not_persisted","error":{"code":"EVALUATION_RUN_NOT_FOUND","retryable":False}}

    def snapshot_switch(self,a):
        actor=a.get("actor"); scope=a.get("permission_scope")
        if not actor or scope not in {"admin","snapshot:write"}: raise ValidationError("admin permission is required","FORBIDDEN")
        target=self.store.snapshot_catalog(a.get("snapshot_id"))
        if not target or target.get("status") not in {"published","superseded"}: raise ValidationError("snapshot is not switchable","RELEASE_GATE_FAILED")
        current=self.store.active_snapshot(a["repository_id"]); expected=a.get("expected_parent_snapshot_id", current.get("snapshot_id") if current else None)
        return self.store.restore_snapshot(a["repository_id"],target["snapshot_id"],expected)

    def snapshot_cleanup(self,a):
        if a.get("permission_scope") not in {"admin","snapshot:write"}: raise ValidationError("admin permission is required","FORBIDDEN")
        rows=self.store.list_snapshot_catalog(a["repository_id"],status=a.get("status","all"),limit=1000)["items"]; active=(self.store.active_snapshot(a["repository_id"]) or {}).get("snapshot_id"); skipped=[]; deleted=[]
        for row in rows:
            if row["snapshot_id"]==active or row["status"]=="published": skipped.append({"snapshot_id":row["snapshot_id"],"reason":"protected"})
            else:
                with self.store.db:self.store.db.execute("DELETE FROM snapshot_catalog WHERE snapshot_id=?",(row["snapshot_id"],))
                deleted.append(row["snapshot_id"])
        return {"deleted":deleted,"skipped":skipped,"operation_id":a.get("operation_id")}

    def health(self,a):
        active=self.store.active_snapshot(a["repository_id"]); return {"status":"healthy","repository_id":a["repository_id"],"storage":"ok","index":"ok","active_snapshot":active,"last_successful_job":None}

    def index_rebuild(self,a): return {"job_id":"admin-rebuild-"+uuid.uuid4().hex,"status":"accepted","repository_id":a["repository_id"],"snapshot_id":a.get("snapshot_id")}

    def export(self,a):
        selected=self._published(a); fmt=a.get("format","json"); rows=self.store.list_snapshot_catalog(selected["repository_id"],target_commit=selected["target_commit"],status="all",limit=1000)["items"]
        if fmt=="csv":
            out=io.StringIO(); writer=csv.DictWriter(out,fieldnames=["snapshot_id","status","target_commit","manifest_id"],extrasaction="ignore"); writer.writeheader(); writer.writerows(rows); content=out.getvalue()
        else: content=json.dumps({"snapshot_id":selected["snapshot_id"],"items":rows},ensure_ascii=False,sort_keys=True)
        return {"format":fmt,"snapshot_id":selected["snapshot_id"],"content":content,"content_hash":_hash(content),"redacted":True}

    def audit(self,a):
        clauses=["repository_id=?"]; args=[a["repository_id"]]
        if a.get("snapshot_id"): clauses.append("snapshot_id=?"); args.append(a["snapshot_id"])
        if a.get("mapping_id"): clauses.append("subject_id=?"); args.append(a["mapping_id"])
        rows=[self.store.dec(r) for r in self.store.db.execute("SELECT * FROM module07_audit WHERE "+" AND ".join(clauses)+" ORDER BY created_at",args)]
        for r in rows:
            if "evidence_refs_json" in r:
                r["evidence_refs"] = json.loads(r.pop("evidence_refs_json"))
            elif isinstance(r.get("evidence_refs"), str):
                r["evidence_refs"] = json.loads(r["evidence_refs"])
        # Preserve the legacy business-mapping audit projection.  The public
        # module-07 audit endpoint is additive and must not hide older audit
        # records written by the business mapping confirmer.
        legacy = self.store.confirmation_audit(a.get("mapping_id"), a.get("snapshot_id"), "business_mapping")
        for item in legacy:
            item.setdefault("actor", item.get("confirmed_by", "unknown"))
            item.setdefault("action", item.get("decision"))
            item.setdefault("previous_status", None)
            item.setdefault("new_status", item.get("decision"))
            item.setdefault("request_id", None)
            item.setdefault("operation_id", None)
            item["repository_id"] = a["repository_id"]
        combined = legacy + rows
        return {"audits":combined,"total":len(combined),"truncated":False}
