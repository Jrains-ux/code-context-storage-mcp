import pytest

from code_context_storage_mcp.router import ToolRouter
from code_context_storage_mcp.store import Store
from code_context_storage_mcp.validators import ValidationError


@pytest.fixture
def router(tmp_path):
    store = Store(str(tmp_path / "db"))
    value = ToolRouter(store)
    yield value
    store.close()


def test_router_dispatches_code_fact_tools_to_code_fact_handler(router, monkeypatch):
    called = []
    monkeypatch.setattr(router.code_facts, "commit", lambda args: called.append(args) or {"committed": True})
    assert router.dispatch("code_facts_commit", {"context": {"repository_id": "r", "target_commit": "c"}}) == {"committed": True}
    assert called == [{"context": {"repository_id": "r", "target_commit": "c"}}]


def test_router_rejects_unknown_tool(router):
    with pytest.raises(ValidationError, match="unknown tool"):
        router.dispatch("not_a_tool", {})
