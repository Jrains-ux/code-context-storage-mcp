from __future__ import annotations

import re
import unicodedata


class SemanticQueryService:
    ALIASES = {
        "关单": "自动关单", "超时关单": "自动关单", "timeout close": "timeout close",
        "支付超时": "支付 超时", "payment timeout": "payment timeout",
    }

    def normalize(self, value: str) -> dict:
        normalized = unicodedata.normalize("NFKC", str(value or "")).casefold().strip()
        normalized = re.sub(r"\s+", " ", normalized)
        alias_terms = []
        expanded = normalized
        for source, target in self.ALIASES.items():
            source_n = unicodedata.normalize("NFKC", source).casefold()
            if source_n in expanded:
                alias_terms.append(target)
                expanded = expanded.replace(source_n, target)
        terms = [item for item in re.split(r"[\s,，。！？!?]+", expanded) if item]
        if len(terms) == 1 and len(terms[0]) > 2 and any("\u4e00" <= char <= "\u9fff" for char in terms[0]):
            terms = list(dict.fromkeys(terms[0]))
        return {"normalized_query": normalized, "normalized_terms": terms,
                "aliases": alias_terms, "term_source": "user+alias" if alias_terms else "user", "round": 1}

    @staticmethod
    def intent(normalized: str) -> str:
        if any(word in normalized for word in ("影响", "impact", "受影响")): return "impact_analysis"
        if any(word in normalized for word in ("路径", "path", "流程", "怎么")): return "path_search"
        if any(word in normalized for word in ("调用", "代码", "code")): return "code_search"
        return "business_flow"

    def refine(self, plan: dict, *, provider_available=True) -> dict:
        if not provider_available:
            return {**plan, "round": 1, "provider": "unavailable", "expanded_terms": [], "degraded": True,
                    "degradation_reasons": ["SEMANTIC_PROVIDER_UNAVAILABLE"]}
        expanded = list(dict.fromkeys(plan["normalized_terms"] + plan.get("aliases", [])))
        return {**plan, "round": 2, "expanded_terms": expanded, "provider": "deterministic",
                "degraded": False, "degradation_reasons": []}
