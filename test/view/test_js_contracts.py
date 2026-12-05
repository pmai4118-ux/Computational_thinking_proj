"""Pytest bridge executing all Node.js client contract tests in test/view/*.test.cjs."""

from __future__ import annotations

from pathlib import Path
import shutil
import subprocess

import pytest

VIEW_TEST_DIR = Path(__file__).resolve().parent


def test_node_client_js_contracts_pass() -> None:
    node_bin = shutil.which("node")
    if node_bin is None:
        pytest.skip("Node.js runtime is not installed in PATH.")

    cjs_files = sorted(str(path) for path in VIEW_TEST_DIR.glob("*.test.cjs"))
    assert cjs_files, "Expected client JS contract tests in test/view/*.test.cjs"

    completed = subprocess.run(
        [node_bin, "--test", *cjs_files],
        cwd=VIEW_TEST_DIR.parents[1],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=60,
        check=False,
    )
    assert completed.returncode == 0, (
        f"Node JS contract suite failed (exit {completed.returncode}):\n"
        f"{completed.stdout}\n{completed.stderr}"
    )
