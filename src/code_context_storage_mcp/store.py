import json
import sqlite3
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]

class Store:
    def __init__(self, database):
        Path(database).parent.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(database)
        self.db.row_factory = sqlite3.Row
        self.db.execute("PRAGMA foreign_keys=ON")
        self.db.executescript((ROOT / "migrations/001_initial.sql").read_text(encoding="utf-8"))

    def close(self): self.db.close()
    def _json(self, value): return json.dumps(value, ensure_ascii=False, sort_keys=True)

    def upsert(self, table, record):
        allowed = {row[1] for row in self.db.execute(f"PRAGMA table_info({table})")}
        data = {k: v for k, v in record.items() if k in allowed}
        for key in list(data):
            if key.endswith("_json") and not isinstance(data[key], str): data[key] = self._json(data[key])
        if table == "edge":
            data["is_heuristic"] = int(bool(data["is_heuristic"]))
        cols = list(data); marks = ",".join("?" for _ in cols)
        updates = ",".join(f"{c}=excluded.{c}" for c in cols if c not in {"node_id", "edge_id", "evidence_id", "semantic_id"})
        key = {"node":"node_id", "edge":"edge_id", "evidence":"evidence_id", "node_semantic":"semantic_id"}[table]
        self.db.execute(f"INSERT INTO {table} ({','.join(cols)}) VALUES ({marks}) ON CONFLICT({key}) DO UPDATE SET {updates}", [data[c] for c in cols])
        self.db.commit(); return data[key]

    def get_nodes(self, repository_id, node_ids=None, file_path=None, target_commit=None):
        q = "SELECT * FROM node WHERE repository_id=?"; args=[repository_id]
        if target_commit: q += " AND target_commit=?"; args.append(target_commit)
        if file_path: q += " AND file_path=?"; args.append(file_path)
        if node_ids: q += " AND node_id IN (%s)" % ",".join("?"*len(node_ids)); args.extend(node_ids)
        return [dict(r) for r in self.db.execute(q, args)]

    def search(self, repository_id, term, limit=20):
        rows = self.db.execute("SELECT nodes_json FROM semantic_fts WHERE repository_id=? AND normalized_term LIKE ? AND status='accepted' LIMIT ?", (repository_id, f"%{term}%", limit))
        ids=[]
        for row in rows: ids.extend(json.loads(row[0]))
        return ids[:limit]

    def traverse(self, node_ids, depth=1, direction="out", limit=100):
        if not node_ids: return []
        seed=",".join("?"*len(node_ids)); args=list(node_ids)+[depth,limit]
        join = "e.from_node_id = walk.node_id" if direction == "out" else "e.to_node_id = walk.node_id" if direction == "in" else "(e.from_node_id = walk.node_id OR e.to_node_id = walk.node_id)"
        q=f"WITH RECURSIVE walk(node_id, depth) AS (SELECT node_id,0 FROM node WHERE node_id IN ({seed}) UNION ALL SELECT CASE WHEN e.from_node_id=walk.node_id THEN e.to_node_id ELSE e.from_node_id END, walk.depth+1 FROM edge e JOIN walk ON {join} WHERE walk.depth < ?) SELECT DISTINCT edge_id FROM edge WHERE from_node_id IN (SELECT node_id FROM walk) OR to_node_id IN (SELECT node_id FROM walk) LIMIT ?"
        return [dict(r) for r in self.db.execute(q,args)]

    def rebuild_fts(self, repository_id, target_commit):
        self.db.execute("DELETE FROM semantic_fts WHERE repository_id=? AND target_commit=?", (repository_id,target_commit))
        rows=self.db.execute("SELECT business_terms_json,node_id,semantic_id FROM node_semantic WHERE repository_id=? AND target_commit=? AND status='accepted'",(repository_id,target_commit))
        terms={}
        for raw,nid,sid in rows:
            for term in json.loads(raw):
                key=term["normalized_term"]; terms.setdefault(key,[]).append({"node_id":nid,"semantic_id":sid,"match_type":term.get("match_type","exact")})
        for term,nodes in terms.items(): self.db.execute("INSERT INTO semantic_fts VALUES (?,?,?,?,?,?,?)",(term,repository_id,None,self._json(nodes),"accepted",None,target_commit))
        self.db.commit(); return len(terms)
