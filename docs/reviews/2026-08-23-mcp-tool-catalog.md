# MCP Tool Catalog

| Design capability | Canonical tool | Compatibility alias | Handler | Access | Status | Evidence |
| --- | --- | --- | --- | --- | --- | --- |
| code node lookup | `node_batch_get` | `get_nodes` | `GraphReadsHandler.get_nodes` | read | implemented | `test_query_read_tools.py`, `test_real_query_mcp_tools.py` |
| evidence lookup | `evidence_batch_get` | `evidence_get` | `GraphReadsHandler.get_evidence` | read | implemented | `test_query_read_tools.py`, `test_real_query_mcp_tools.py` |
| graph context | `graph_context_get` | `code_context_get` | `GraphReadsHandler.get_graph_context` | read | implemented | `test_graph_context_contract.py` |
| node search | `search_nodes` | none | `GraphReadsHandler.search_nodes` | read | implemented | catalog/schema and query regression |
| edge lookup | `get_edges` | none | `GraphReadsHandler.get_edges` | read | implemented | catalog/schema and query regression |
| path analysis | `find_paths` | none | `GraphReadsHandler.find_paths` | read | implemented | bounded graph contract |
| impact analysis | `analyze_impact` | none | `GraphReadsHandler.analyze_impact` | read | implemented | bounded graph contract |
| graph traversal | `traverse_graph` | none | `GraphReadsHandler.traverse_graph` | read | implemented | bounded graph contract |
| mapping search | `business_mapping_search` | `business_mapping_list` | `BusinessRecordsHandler.mapping_search` | read | implemented | business query tests |
| mapping detail | `business_mapping_get` | none | `BusinessRecordsHandler.mapping_get` | read | implemented | business query tests |
| mapping expansion | `business_mapping_expand` | none | `BusinessRecordsHandler.mapping_expand` | read | implemented | business query tests |
| mapping reverse lookup | `business_mapping_reverse` | none | `BusinessRecordsHandler.mapping_reverse` | read | implemented | business query tests |
| mapping decision | `business_mapping_confirm` | none | `BusinessRecordsHandler.mapping_confirm` | write | implemented | CAS contract |
| snapshot publish | `publish` | none | `SyncHandler.publish` | write | implemented | sync publish gate tests |

The remaining design-only ingestion, push, evidence verification, dictionary write,
and other administrative capabilities are intentionally not claimed as registered
canonical tools in this change. They remain outside the current Handler/Store
evidence boundary.
