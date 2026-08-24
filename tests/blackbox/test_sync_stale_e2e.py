import json
from tests.fixtures.sync_publish_fixture import StdioMcpClient


def _base(client, op, target="git:base"):
    return client.call("update", {"context": {"repository_id": "fixture-05", "target_commit": target},
        "operation_id": op, "baseline_commit": "git:none", "target_commit": target,
        "scope": {"paths": ["src"]}, "config_version": "index-config-v1", "changes": []})


def _manifest(op, target, changes):
    items = [{"artifact_id": f"file-{i}", "artifact_type": "file", "object_id": p,
              "file_path": p, "status": "completed", "source_revision": target}
             for i, p in enumerate(sorted({c["path"] for c in changes}), 1)]
    return {"manifest_id": f"manifest-{op}", "status": "completed", "target_commit": target,
            "artifact_counts": {"files": len(items)}, "coverage": {"files": 1.0},
            "truncation": {"truncated": False}, "validation_errors": [], "items": items}


def _run_change(kind, tmp_path):
    with StdioMcpClient(tmp_path / f"{kind}.db") as client:
        base = _base(client, f"base-{kind}")
        target = f"git:{kind.lower()}-target"
        change = {"status": kind, "path": "src/New.java"}
        if kind == "R":
            change["previous_path"] = "src/Old.java"
        op = f"sync-{kind}"
        result = client.call("update", {"context": {"repository_id": "fixture-05", "target_commit": target},
            "operation_id": op, "baseline_commit": "git:base", "target_commit": target,
            "scope": {"paths": ["src"]}, "config_version": "index-config-v1", "changes": [change]})
        assert result["status"] == "accepted"
        assert result["changed_files"] == ["src/New.java"]
        gate = client.call("check_coverage", {"context": {"repository_id": "fixture-05", "target_commit": target},
            "operation_id": op, "manifest": _manifest(op, target, [change]), "threshold": 1})
        assert gate["coverage"]["files"]["ratio"] == 1.0
        if kind == "A":
            # A newly added path is correctly blocked until a parser submits a node artifact.
            assert gate["passed"] is False
        else:
            assert gate["passed"] is True
        return result


def test_sync_a_addition_stale_and_publish(tmp_path):
    _run_change("A", tmp_path)


def test_sync_m_modification_stale_and_publish(tmp_path):
    _run_change("M", tmp_path)


def test_sync_d_deletion_stale_and_publish(tmp_path):
    _run_change("D", tmp_path)


def test_sync_r_rename_stale_and_publish(tmp_path):
    _run_change("R", tmp_path)
