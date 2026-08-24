"""Black-box probe for the Bootstrap/Sync public entry point.

The command is deliberately supplied by the environment. This test must not
import the implementation package or inspect its storage directly.
"""

import os
import shlex
import subprocess

import pytest


PUBLIC_COMMAND_ENV = "CODE_CONTEXT_BOOTSTRAP_MCP_COMMAND"


def test_blackbox_transport_and_fixture_smoke():
    command = os.environ.get(PUBLIC_COMMAND_ENV, "fastmcp list --command code-context-storage-mcp --json --timeout 10")

    completed = subprocess.run(
        shlex.split(command, posix=False),
        check=False,
        capture_output=True,
        text=True,
        timeout=30,
    )
    assert completed.returncode == 0, (
        f"public Bootstrap/Sync smoke command failed with exit code "
        f"{completed.returncode}: {completed.stdout}\n{completed.stderr}"
    )
    assert '"ingest"' in completed.stdout
