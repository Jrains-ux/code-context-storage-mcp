from collections import deque


def find_simple_paths(nodes, edges, starts, targets, max_depth=10, max_paths=20):
    node_ids = {n["node_id"] for n in nodes}
    adjacency = {node_id: [] for node_id in node_ids}
    for edge in sorted(edges, key=lambda item: item.get("edge_id", "")):
        if edge.get("from_node_id") in adjacency and edge.get("to_node_id") in node_ids:
            adjacency[edge["from_node_id"]].append((edge["to_node_id"], edge))
    paths = []
    queue = deque((start, [start], []) for start in sorted(set(starts)) if start in node_ids)
    while queue and len(paths) < max_paths:
        current, path_nodes, path_edges = queue.popleft()
        if current in targets:
            paths.append({"node_ids": path_nodes, "edge_ids": [e["edge_id"] for e in path_edges], "path_length": len(path_edges), "has_async_call": any(e.get("edge_type") == "dispatches" for e in path_edges), "has_external_call": any(e.get("edge_type") in {"calls_external", "publishes"} for e in path_edges), "evidence_refs": sorted({ref for e in path_edges for ref in e.get("evidence_refs", [])})})
            continue
        if len(path_edges) >= max_depth:
            continue
        for neighbor, edge in adjacency.get(current, []):
            if neighbor not in path_nodes:
                queue.append((neighbor, path_nodes + [neighbor], path_edges + [edge]))
    return paths, bool(queue)


def classify_impact(nodes, edges, start_node_ids, direction):
    start = set(start_node_ids)
    result = {"callers": [], "callees": [], "data_dependencies": [], "external_dependencies": [], "evidence_refs": []}
    for edge in sorted(edges, key=lambda item: item.get("edge_id", "")):
        kind = edge.get("edge_type")
        source, target = edge.get("from_node_id"), edge.get("to_node_id")
        if direction in {"out", "both"} and source in start:
            bucket = "callees" if kind in {"calls", "dispatches"} else "data_dependencies" if kind in {"reads", "writes", "transforms"} else "external_dependencies" if kind in {"calls_external", "publishes"} else None
            if bucket: result[bucket].append(target)
        if direction in {"in", "both"} and target in start:
            bucket = "callers" if kind in {"calls", "dispatches"} else "data_dependencies" if kind in {"reads", "writes", "transforms"} else "external_dependencies" if kind in {"calls_external", "publishes"} else None
            if bucket: result[bucket].append(source)
        result["evidence_refs"].extend(edge.get("evidence_refs", []))
    for key in result:
        if isinstance(result[key], list): result[key] = list(dict.fromkeys(result[key]))
    return result
