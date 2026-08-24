from .contracts import TOOLS, CANONICAL_TOOLS, COMPATIBILITY_ALIASES
from .validators import ValidationError
from .errors import UnknownMethodError
from .handlers.code_facts import CodeFactsHandler
from .handlers.graph_reads import GraphReadsHandler
from .handlers.business_records import BusinessRecordsHandler
from .handlers.sync import SyncHandler
from .services.sync_service import SyncService
from .services.query_service import QueryService
from .services.query_trace_service import QueryTraceService
from .services.push_service import PushService
from .services.skill_runner_service import SkillRunnerService
from .services.module07_service import Module07Service
from .admin_boundary import unsupported_result


class ToolRouter:
    def __init__(self, store):
        self.code_facts = CodeFactsHandler(store)
        self.graph_reads = GraphReadsHandler(store)
        self.business_records = BusinessRecordsHandler(store)
        self.sync = SyncHandler(store)
        self.sync_service = SyncService(store)
        self.query_trace = QueryTraceService()
        self.query_service = QueryService(store, self.query_trace)
        self.push_service = PushService(store)
        self.skill_runner = SkillRunnerService(self)
        self.module07 = Module07Service(store)
        self._mapping = {
            "code_facts_validate": self.code_facts.validate_facts,
            "code_facts_commit": lambda arguments: self.code_facts.commit(arguments),
            "edge_validate": self.code_facts.validate_edges,
            "edge_batch_upsert": self.code_facts.upsert_edges,
            "node_semantic_validate": self.code_facts.validate_semantics,
            "node_semantic_batch_upsert": self.code_facts.upsert_semantics,
            "semantic_confirm": self.code_facts.confirm_semantics,
            "semantic_fts_rebuild": self.graph_reads.rebuild_semantic_index,
            "node_batch_get": self.graph_reads.get_nodes,
            "evidence_batch_get": self.graph_reads.get_evidence,
            "graph_context_get": self.graph_reads.get_graph_context,
            "business_candidates_validate": self.business_records.validate_candidates,
            "business_directory_batch_upsert": self.business_records.upsert_directory,
            "business_contexts_batch_upsert": self.business_records.upsert_contexts,
            "business_mappings_validate": self.business_records.validate_mappings,
            "business_mappings_batch_upsert": self.business_records.upsert_mappings,
            "business_coverage_record": self.business_records.record_coverage,
            "business_directory_get": self.business_records.get_directory,
            "list_scopes": self.business_records.list_scopes,
            "list_domains": self.business_records.list_domains,
            "list_concepts": self.business_records.list_concepts,
            "business_context_list": self.business_records.list_contexts,
            "list_contexts": self.business_records.list_contexts,
            "dict_write": self.business_records.dict_write,
            "dict_read": self.business_records.dict_read,
            "business_mapping_list": self.business_records.list_mappings,
            "search_paths": self.business_records.search_paths,
            "semantic_term_search": self.graph_reads.search_semantic_terms,
            "search_nodes": self.graph_reads.search_nodes,
            "get_edges": self.graph_reads.get_edges,
            "find_paths": self.graph_reads.find_paths,
            "analyze_impact": self.graph_reads.analyze_impact,
            "traverse_graph": self.graph_reads.traverse_graph,
            "code_context_get": self.graph_reads.code_context_get,
            "evidence_get": self.graph_reads.get_evidence,
            "business_mapping_search": self.business_records.mapping_search,
            "business_mapping_get": self.business_records.mapping_get,
            "business_mapping_expand": self.business_records.mapping_expand,
            "business_mapping_reverse": self.business_records.mapping_reverse,
            "business_mapping_confirm": self.business_records.mapping_confirm,
            "confirm": self.business_records.mapping_confirm,
            "confirmation_audit": self.business_records.confirmation_audit,
            "business_fts_rebuild": lambda arguments: self.business_records.rebuild_fts(arguments),
            "ingest": self.sync_service.ingest,
            "update": self.sync_service.update,
            "detect_conflicts": lambda arguments: self.sync_service.detect_conflicts(arguments["operation_id"], arguments["context"]),
            "check_coverage": self.sync_service.check_coverage,
            "publish": self.sync_service.publish,
            "job": self.sync_service.job,
            "status": self.sync_service.status,
            "stale_event": self.sync_service.stale_event,
            "stale_event_read": self.sync_service.stale_event_read,
            "evidence_verify": self.sync_service.evidence_verify,
            "snapshot_catalog": self.sync_service.snapshot_catalog,
            "job_cancel": lambda arguments: self.sync_service.job({**arguments, "action": "cancel"}),
            "job_resume": lambda arguments: self.sync_service.job({**arguments, "action": "resume"}),
            "push": self.push_service.push,
            "query": self.query_service.query,
            "query_trace_read": self.query_trace.read,
            "skill_trigger": self.skill_runner.trigger,
            "skill_status": self.skill_runner.status,
            "skill_events": self.skill_runner.events,
            "mining_discover": self.module07.mining_discover,
            "mining_run": self.module07.mining_run,
            "knowledge_generate": self.module07.knowledge_generate,
            "knowledge_confirm": self.module07.knowledge_confirm,
            "knowledge_reject": self.module07.knowledge_reject,
            "knowledge_command_status": self.module07.knowledge_command_status,
            "evaluation_golden_set": self.module07.evaluation_golden_set,
            "evaluation_run": self.module07.evaluation_run,
            "evaluation_get": self.module07.evaluation_get,
            "snapshot_switch": self.module07.snapshot_switch,
            "snapshot_cleanup": self.module07.snapshot_cleanup,
            "health": self.module07.health,
            "index_rebuild": self.module07.index_rebuild,
            "export": self.module07.export,
            "confirmation_audit": self.module07.audit,
        }
        self._mapping.update({name: lambda arguments, operation=name: unsupported_result(operation) for name in ("snapshot_list", "snapshot_delete", "stale_mapping_cleanup", "health_check", "export_json", "export_csv")})

    def dispatch(self, tool_name, arguments):
        resolved = COMPATIBILITY_ALIASES.get(tool_name, tool_name)
        if resolved not in self._mapping or (tool_name not in TOOLS and tool_name not in CANONICAL_TOOLS):
            raise UnknownMethodError(tool_name)
        return self._mapping[resolved](arguments)
