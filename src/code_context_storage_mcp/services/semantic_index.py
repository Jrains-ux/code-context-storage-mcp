from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from ..store import Store


class SemanticIndex:
    def __init__(self, store: Store):
        self.store = store

    def rebuild(
        self,
        repository_id: str,
        target_commit: str,
        include_statuses: tuple[str, ...] | list[str] | None = None,
    ) -> dict:
        return self.store.semantic_term_rebuild(
            repository_id, target_commit, include_statuses
        )

    def search(
        self, repository_id: str, target_commit: str, term: str, limit: int = 20
    ) -> list[dict]:
        return self.store.semantic_term_search(repository_id, target_commit, term, limit)
