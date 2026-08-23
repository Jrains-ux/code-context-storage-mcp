import pytest

from code_context_storage_mcp.services.semantic_index import SemanticIndex
from code_context_storage_mcp.store import Store


@pytest.fixture
def store(tmp_path):
    value = Store(str(tmp_path / "context.db"))
    yield value
    value.close()


def semantic(semantic_id, node_id, term, repository_id, target_commit):
    return {
        "semantic_id": semantic_id,
        "node_id": node_id,
        "repository_id": repository_id,
        "summary": f"Summary for {semantic_id}",
        "business_terms_json": [{"normalized_term": term, "concept_id": None}],
        "semantic_source": "ai_inferred",
        "evidence_refs_json": [],
        "status": "accepted",
        "target_commit": target_commit,
    }


def save_semantics(store, records):
    for record in records:
        store.upsert(
            "node",
            {
                "node_id": record["node_id"],
                "repository_id": record["repository_id"],
                "kind": "Behavior",
                "name": record["node_id"],
                "qualified_name": f"example.{record['node_id']}",
                "file_path": f"{record['node_id']}.java",
                "start_line": 1,
                "end_line": 2,
                "language": "java",
                "payload_json": {},
                "evidence_refs_json": [],
                "target_commit": record["target_commit"],
            },
        )
    store.atomic_semantics(records)


def test_rebuild_keeps_two_semantics_for_the_same_term(store):
    records = [
        semantic("s-1", "n-1", "payment", "repo", "commit-a"),
        semantic("s-2", "n-2", "payment", "repo", "commit-a"),
    ]
    save_semantics(store, records)

    rebuilt = SemanticIndex(store).rebuild("repo", "commit-a")

    assert rebuilt["indexed_entries"] == 2
    assert {
        row["semantic_id"]
        for row in SemanticIndex(store).search("repo", "commit-a", "payment")
    } == {"s-1", "s-2"}


def test_search_never_returns_another_target_commit(store):
    records = [
        semantic("s-a", "n-a", "payment", "repo", "commit-a"),
        semantic("s-b", "n-b", "payment", "repo", "commit-b"),
    ]
    save_semantics(store, records)
    index = SemanticIndex(store)
    index.rebuild("repo", "commit-a")
    index.rebuild("repo", "commit-b")

    assert [
        row["semantic_id"] for row in index.search("repo", "commit-a", "payment")
    ] == ["s-a"]


def test_default_semantic_rebuild_excludes_candidate(store):
    records = [
        semantic("candidate", "n-candidate", "payment", "repo", "commit-a"),
        semantic("accepted", "n-accepted", "payment", "repo", "commit-a"),
    ]
    records[0]["status"] = "candidate"
    save_semantics(store, records)
    rebuilt = SemanticIndex(store).rebuild("repo", "commit-a")
    assert rebuilt["indexed_semantics"] == 1
    assert [row["semantic_id"] for row in SemanticIndex(store).search("repo", "commit-a", "payment")] == ["accepted"]


def test_stale_accepted_semantic_is_not_indexed(store):
    record = semantic("stale", "n-stale", "payment", "repo", "commit-a")
    record["stale"] = 1
    save_semantics(store, [record])
    assert SemanticIndex(store).rebuild("repo", "commit-a")["indexed_semantics"] == 0
