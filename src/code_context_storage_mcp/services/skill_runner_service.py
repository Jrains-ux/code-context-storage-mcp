from __future__ import annotations

import hashlib
import json
import time
import uuid

from ..validators import ValidationError


class SkillRunnerService:
    """Public orchestration boundary.

    This service deliberately depends on ToolRouter, not Store.  It records
    protocol events and invokes only the same public tool dispatch boundary a
    client may invoke over MCP.
    """

    SKILLS = {"bootstrap", "sync", "query", "mining", "knowledge_generate", "evaluation", "admin"}
    UNPROVABLE = {
        "mining": "BLACKBOX_UNPROVABLE_MINING",
        "knowledge_generate": "BLACKBOX_UNPROVABLE_KNOWLEDGE_GENERATE",
        "evaluation": "BLACKBOX_UNPROVABLE_EVALUATION_RUN",
        "admin": "BLACKBOX_UNPROVABLE_ADMIN",
    }

    def __init__(self, router):
        self.router = router
        self._jobs: dict[str, dict] = {}

    @staticmethod
    def _hash(value):
        return "sha256:" + hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False, default=str).encode()).hexdigest()

    def _event(self, job, kind, **fields):
        job["events"].append({"seq": len(job["events"]) + 1, "event_id": uuid.uuid4().hex,
                              "trace_id": job["trace_id"], "kind": kind, "timestamp": time.time(), **fields})

    def _context(self, payload, result=None):
        result = result or {}
        return {
            "repository_id": payload.get("repository_id") or (payload.get("context") or {}).get("repository_id"),
            "source_revision": result.get("content_revision") or result.get("target_commit") or payload.get("source_revision") or payload.get("target_commit"),
            "snapshot_id": result.get("snapshot_id") or payload.get("snapshot_id"),
            "config_version": payload.get("config_version") or "skill-default",
            "tool_version": payload.get("tool_version") or "code-context-mcp/2.0",
            "schema_version": payload.get("schema_version") or "skill.v1",
        }

    def _parsed(self, request):
        skill = request["skill_name"]
        payload = request.get("payload") or {}
        trigger = request.get("trigger_text", "")
        expected = {
            "bootstrap": ("bootstrap", "build"), "sync": ("sync", "update"),
            "query": ("query", "search"), "mining": ("mining", "candidate"),
            "knowledge_generate": ("knowledge_generate", "generate"),
            "evaluation": ("evaluation", "evaluate"), "admin": ("admin", "snapshot"),
        }[skill]
        warnings = []
        if not trigger.strip():
            warnings.append("empty_trigger_text")
        return {"skill_name": skill, "intent": expected[0],
                "repository_id": payload.get("repository_id") or (payload.get("context") or {}).get("repository_id"),
                "source_revision": payload.get("source_revision") or payload.get("target_commit"),
                "snapshot_id": payload.get("snapshot_id"), "scope": payload.get("scope", {}),
                "context_id": payload.get("context_id"), "term_plan": {"trigger_text": trigger},
                "config_version": payload.get("config_version") or "skill-default",
                "request_hash": self._hash(request), "schema_version": request.get("schema_version", "skill.v1"),
                "tool_version": request.get("tool_version", "code-context-mcp/2.0"), "parse_warnings": warnings}

    def trigger(self, arguments):
        for field in ("request_id", "operation_id", "skill_name", "trigger_text", "payload"):
            if field not in arguments or arguments[field] in (None, ""):
                code = "SKILL_NAME_REQUIRED" if field == "skill_name" else "REQUEST_ID_REQUIRED" if field == "request_id" else "SCHEMA_INVALID"
                raise ValidationError(f"{field} is required", code, {"field": field})
        if arguments["skill_name"] not in self.SKILLS:
            raise ValidationError("skill is not registered", "SKILL_NOT_FOUND", {"skill_name": arguments["skill_name"]})
        schema = arguments.get("schema_version", "skill.v1")
        if schema != "skill.v1":
            raise ValidationError("skill schema version is unsupported", "UNSUPPORTED_SCHEMA_VERSION", {"schema_version": schema})
        job_id = "job-skill-" + arguments["operation_id"]
        existing = self._jobs.get(job_id)
        request_hash = self._hash(arguments)
        if existing:
            if existing["request_hash"] != request_hash:
                raise ValidationError("skill operation payload conflicts", "OPERATION_PAYLOAD_CONFLICT", {"job_id": job_id})
            return self._summary(existing, replay=True)
        job = {"job_id": job_id, "trace_id": "trace-skill-" + uuid.uuid4().hex,
               "request_id": arguments["request_id"], "operation_id": arguments["operation_id"],
               "skill_name": arguments["skill_name"], "request_hash": request_hash,
               "status": "accepted", "result": None, "events": [], "execution_context": self._context(arguments["payload"])}
        self._jobs[job_id] = job
        self._event(job, "skill.trigger", request_id=arguments["request_id"], operation_id=arguments["operation_id"],
                    skill_name=arguments["skill_name"], request_hash=request_hash, payload=arguments["payload"])
        parsed = self._parsed(arguments)
        job["parsed"] = parsed
        job["execution_context"] = self._context(arguments["payload"], parsed)
        self._event(job, "skill.parsed", operation_id=arguments["operation_id"], skill_name=arguments["skill_name"], parsed=parsed)
        try:
            result = self._execute(job, arguments, parsed)
            job["result"] = result
            job["status"] = "completed" if not result.get("error") else "failed"
        except ValidationError as exc:
            job["status"] = "failed"
            job["result"] = {"status": "failed", "error": {"code": exc.code, "message": str(exc), "details": exc.details, "retryable": exc.retryable}}
        self._event(job, "skill.completed" if job["status"] == "completed" else "skill.failed", operation_id=job["operation_id"], result=job["result"])
        return self._summary(job)

    def _call(self, job, tool, payload):
        self._event(job, "mcp.request", tool=tool, skill_name=job["skill_name"], operation_id=job["operation_id"],
                    request_hash=self._hash(payload), execution_context=self._context(payload))
        result = self.router.dispatch(tool, payload)
        self._event(job, "mcp.response", tool=tool, skill_name=job["skill_name"], operation_id=job["operation_id"],
                    status="failed" if result.get("error") else "ok", result=result)
        return result

    def _execute(self, job, request, parsed):
        payload = dict(request["payload"])
        if payload.get("requires_confirmation") and not payload.get("confirmation"):
            raise ValidationError("explicit confirmation is required", "SKILL_CONFIRMATION_REQUIRED", {"skill_name": job["skill_name"]})
        payload.setdefault("request_id", request["request_id"])
        payload.setdefault("operation_id", request["operation_id"])
        payload.setdefault("config_version", parsed["config_version"])
        if payload.get("repository_id") and not isinstance(payload.get("context"), dict):
            payload["context"] = {"repository_id": payload["repository_id"]}
        if job["skill_name"] in self.UNPROVABLE:
            return {"status": "blocked", "classification": self.UNPROVABLE[job["skill_name"]],
                    "message": "no public downstream entry is available", "job_id": job["job_id"]}
        if job["skill_name"] == "bootstrap":
            ingest = self._call(job, "ingest", payload)
            if ingest.get("error"): return ingest
            context = {"repository_id": ingest["repository_id"], "target_commit": ingest["target_commit"]}
            common = {"context": context, "operation_id": request["operation_id"], "run_id": ingest["run_id"]}
            self._call(job, "job", common)
            self._call(job, "detect_conflicts", common)
            coverage = self._call(job, "check_coverage", {**common, "threshold": payload.get("coverage_threshold", 1)})
            if coverage.get("passed") is False: return coverage
            published = self._call(job, "publish", {**common, "manifest_id": ingest["manifest_id"], "expected_parent_snapshot_id": payload.get("expected_parent_snapshot_id")})
            if published.get("error"): return published
            final = self._call(job, "status", {"context": context, "operation_id": request["operation_id"]})
            final.setdefault("source_revision", context["target_commit"])
            final.setdefault("snapshot_id", published.get("snapshot_id"))
            job["execution_context"].update({"source_revision": context["target_commit"], "snapshot_id": published.get("snapshot_id")})
            return final
        if job["skill_name"] == "sync":
            return self._call(job, "update", payload)
        if job["skill_name"] == "query":
            return self._call(job, "query", payload)
        raise ValidationError("skill execution is not available", "BLACKBOX_UNPROVABLE_SKILL")

    def _summary(self, job, replay=False):
        return {"request_id": job["request_id"], "operation_id": job["operation_id"], "status": "accepted" if job["status"] == "accepted" else job["status"],
                "job_id": job["job_id"], "trace_id": job["trace_id"], "execution_context": job["execution_context"],
                "result": job["result"], "idempotent_replay": replay}

    def status(self, arguments):
        job = self._jobs.get(arguments.get("job_id"))
        if not job: raise ValidationError("skill job not found", "SKILL_TRIGGER_NOT_FOUND", {"job_id": arguments.get("job_id")})
        return self._summary(job)

    def events(self, arguments):
        job = self._jobs.get(arguments.get("job_id"))
        if not job and arguments.get("trace_id"):
            job = next((item for item in self._jobs.values() if item["trace_id"] == arguments["trace_id"]), None)
        if not job: raise ValidationError("skill events not found", "SKILL_EVENT_NOT_FOUND", {"job_id": arguments.get("job_id")})
        return {"status": "ok", "job_id": job["job_id"], "trace_id": job["trace_id"], "events": list(job["events"]), "total": len(job["events"])}
