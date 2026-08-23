from code_context_storage_mcp.router import ToolRouter
from code_context_storage_mcp.store import Store


def test_business_directory_round_trips_contract_fields(tmp_path):
    store = Store(tmp_path / "directory.db")
    router = ToolRouter(store)
    context = {"repository_id": "orders", "target_commit": "a" * 40}
    evidence = {"evidence_id": "ev-directory", "repository_id": "orders", "evidence_type": "source_range", "file_path": "orders.py", "start_line": 1, "end_line": 2, "source_revision": "a" * 40, "extractor": "test"}
    router.dispatch("code_facts_commit", {"context": context, "nodes": [], "evidence": [evidence]})
    common = {**context, "status": "candidate", "source": "ai_inferred", "evidence_refs": ["ev-directory"]}
    directory = {
        "scopes": [{**common, "scope_id": "scope-order", "business_scope": "order", "name": "Order", "display_name": "订单", "description": "订单生命周期", "summary": "订单业务"}],
        "domains": [{**common, "domain_id": "domain-close", "scope_id": "scope-order", "domain": "order.lifecycle", "name": "Close", "display_name": "关单", "description": "订单关闭领域", "summary": "关单业务"}],
        "concepts": [{**common, "concept_id": "order.lifecycle.close", "domain_id": "domain-close", "concept": "order.lifecycle.close", "name": "Close Order", "display_name": "订单关闭", "type": "flow", "aliases": ["关单"], "entry_rules": [{"repository_name": "orders", "path": "src/order/CloseService.py", "class_name_equals": "CloseService"}], "normalized_name": "order.lifecycle.close", "summary": "订单关闭"}],
    }
    router.dispatch("business_directory_batch_upsert", {"context": context, **directory})
    result = router.dispatch("business_directory_get", context)
    assert result["scopes"][0]["display_name"] == "订单"
    assert result["concepts"][0]["aliases"] == ["关单"]
    assert result["concepts"][0]["entry_rules"][0]["path"] == "src/order/CloseService.py"
