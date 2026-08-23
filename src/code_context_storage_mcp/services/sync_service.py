from typing import TypedDict


class ImpactClosure(TypedDict):
    files: list[str]
    previous_files: list[str]
    node_ids: list[str]
    edge_ids: list[str]
    semantic_ids: list[str]
    evidence_ids: list[str]
    mapping_ids: list[str]
    unresolved: list[dict[str, str]]
    truncated: bool


class SyncService:
    """Business-level sync calculations used by the MCP adapter."""

    def __init__(self, store):
        self.store = store
        self._adapter = None

    def _handler(self):
        if self._adapter is None:
            from ..handlers import Handler
            from ..handlers.sync import SyncHandler
            adapter = object.__new__(SyncHandler)
            Handler.__init__(adapter, self.store)
            adapter.service = self
            self._adapter = adapter
        return self._adapter

    def update(self, arguments):
        return self._handler().update(arguments)

    def check_coverage(self, arguments):
        return self._handler().check_coverage(arguments)

    def publish(self, arguments):
        return self._handler().publish(arguments)

    def job(self, arguments):
        return self._handler().job(arguments)

    def status(self, arguments):
        return self._handler().status(arguments)

    def impact_closure(self, operation_id: str, context: dict) -> ImpactClosure:
        changes = self.store.sync_changes(operation_id)
        files = [change["file_path"] for change in changes]
        previous_files = [change["previous_file_path"] for change in changes if change.get("previous_file_path")]
        paths = list(dict.fromkeys(files + previous_files))
        nodes = []
        for path in paths:
            nodes.extend(self.store.nodes(context, file_path=path))
        nodes = list({node["node_id"]: node for node in nodes}.values())
        node_ids = [node["node_id"] for node in nodes]
        graph = self.store.graph(context, node_ids, "both", 3, node_budget=100, edge_budget=200) if node_ids else {"nodes": [], "edges": [], "truncated": False}
        closure_nodes = {node["node_id"] for node in graph["nodes"]}
        closure_nodes.update(node_ids)
        edge_ids = [edge["edge_id"] for edge in graph["edges"]]
        semantic_rows = self.store.semantics(context, list(closure_nodes), include_stale=True) if closure_nodes else []
        semantic_ids = [row["semantic_id"] for row in semantic_rows]
        evidence_ids = []
        for row in nodes + graph["nodes"] + graph["edges"] + semantic_rows:
            for evidence_id in row.get("evidence_refs", []):
                if evidence_id not in evidence_ids:
                    evidence_ids.append(evidence_id)
        mapping_ids = []
        for mapping in self.store.business_mappings(context):
            referenced_nodes = {item if isinstance(item, str) else item.get("node_id") for item in mapping.get("nodes", [])}
            referenced_edges = {item if isinstance(item, str) else item.get("edge_id") for item in mapping.get("edges", [])}
            if referenced_nodes & closure_nodes or referenced_edges & set(edge_ids):
                mapping_ids.append(mapping["mapping_id"])
        unresolved = []
        for change in changes:
            if change["change_kind"] == "added" and not any(node.get("file_path") == change["file_path"] for node in nodes):
                unresolved.append({"file": change["file_path"], "reason": "no_analysis_artifact"})
        for change in changes:
            if change["change_kind"] in {"deleted", "renamed"}:
                event = self.store.create_stale_event({
                    "event_id": f"stale-{operation_id}-{change['file_path']}",
                    "operation_id": operation_id,
                    "repository_id": context["repository_id"],
                    "baseline_commit": change.get("baseline_commit", ""),
                    "target_commit": context["target_commit"],
                    "change_kind": change["change_kind"],
                    "file_path": change["file_path"],
                    "previous_file_path": change.get("previous_file_path"),
                    "reason": "deleted_or_renamed_requires_revalidation",
                    "affected_objects": [],
                })
                self.store.mark_stale_for_event(event)
        return {
            "files": files,
            "previous_files": previous_files,
            "node_ids": sorted(closure_nodes),
            "edge_ids": sorted(set(edge_ids)),
            "semantic_ids": sorted(set(semantic_ids)),
            "evidence_ids": evidence_ids,
            "mapping_ids": sorted(set(mapping_ids)),
            "unresolved": unresolved,
            "truncated": bool(graph.get("truncated")),
        }

    def detect_conflicts(self, operation_id: str, context: dict) -> dict:
        return self._handler().detect_conflicts({"operation_id": operation_id, "context": context})

    def mark_stale_objects(self, impact: ImpactClosure, reason: str) -> None:
        self.store.mark_stale_for_event({"reason": reason, "affected_objects": impact["node_ids"] + impact["edge_ids"]})
