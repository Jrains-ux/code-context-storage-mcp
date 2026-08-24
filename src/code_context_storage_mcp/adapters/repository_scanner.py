"""Read-only repository scanning used by the public ingest control plane."""
from __future__ import annotations

import hashlib
from pathlib import Path


class RepositoryScanner:
    def scan(self, repository_path: str, scope: dict | None = None) -> dict:
        root = Path(repository_path).resolve()
        if not root.is_dir():
            raise FileNotFoundError(repository_path)
        files = []
        digest = hashlib.sha256()
        for path in sorted(p for p in root.rglob("*") if p.is_file() and ".git" not in p.parts):
            relative = path.relative_to(root).as_posix()
            data = path.read_bytes()
            digest.update(relative.encode())
            digest.update(b"\0")
            digest.update(data)
            files.append({"path": relative, "size": len(data), "content_hash": hashlib.sha256(data).hexdigest()})
        return {"root": root, "files": files, "source_revision": "content:" + digest.hexdigest()}
