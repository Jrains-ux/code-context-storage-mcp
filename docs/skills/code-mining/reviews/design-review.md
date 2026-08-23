# Design Review: code-mining

## Result

Pass with one external dependency boundary. Mining Skill owns scheduling; Code Mining remains a single-module worker.

- Node discovery is deterministic and rule-driven; AI cannot invent formal nodes.
- Edge analysis is AI-owned but every source node has an explicit analysis unit and terminal result.
- The relation matrix prevents unsupported kind-to-kind edges.
- AI edges are immediately `active` by agreed contract, but retain `ai_inferred` and `is_heuristic=true` for traceability.
- Java parser and MCP Tool implementations are external runtime dependencies. This Skill defines their required behavior and must stop when they are unavailable.
- The root Code Mining process log records module completion; file-level process logs remain mandatory evidence for each file stage.
