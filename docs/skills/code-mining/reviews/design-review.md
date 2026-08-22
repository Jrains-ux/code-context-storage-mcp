# Design Review: code-mining

## Result

Pass with one external dependency boundary.

- Node discovery is deterministic and rule-driven; AI cannot invent formal nodes.
- Edge analysis is AI-owned but every source node has an explicit analysis unit and terminal result.
- The relation matrix prevents unsupported kind-to-kind edges.
- AI edges are immediately `active` by agreed contract, but retain `ai_inferred` and `is_heuristic=true` for traceability.
- Java parser and MCP Tool implementations are external runtime dependencies. This Skill defines their required behavior and must stop when they are unavailable.
