"""Tests for CompanionSandbox and filesystem containment."""

from __future__ import annotations

from pathlib import Path
import pytest

from companion.sandbox import (
    CompanionSandbox,
    SandboxError,
    SandboxSecurityError,
)


def test_sandbox_write_and_read(tmp_path: Path):
    sandbox_dir = tmp_path / "sandbox"
    sandbox = CompanionSandbox(sandbox_dir)

    target = sandbox.write_text("hello.txt", "Hola Malbolgato!", notify=False)
    assert target.exists()
    assert sandbox.read_text("hello.txt") == "Hola Malbolgato!"


def test_sandbox_nested_directories(tmp_path: Path):
    sandbox_dir = tmp_path / "sandbox"
    sandbox = CompanionSandbox(sandbox_dir)

    sandbox.write_text("notes/2026/plan.md", "# Plan 2026", notify=False)
    assert sandbox.read_text("notes/2026/plan.md") == "# Plan 2026"

    entries = sandbox.list_files("notes")
    assert any(e.path == "notes/2026" and e.is_dir for e in entries)


def test_sandbox_blocks_path_traversal(tmp_path: Path):
    sandbox_dir = tmp_path / "sandbox"
    sandbox = CompanionSandbox(sandbox_dir)

    # Attempt to write outside sandbox root
    with pytest.raises(SandboxSecurityError, match="escapes sandbox boundary"):
        sandbox.write_text("../secret.txt", "evil", notify=False)

    with pytest.raises(SandboxSecurityError, match="escapes sandbox boundary"):
        sandbox.read_text("../../etc/passwd")


def test_sandbox_search(tmp_path: Path):
    sandbox_dir = tmp_path / "sandbox"
    sandbox = CompanionSandbox(sandbox_dir)

    sandbox.write_text("doc1.txt", "ISyCo monorepo and companion", notify=False)
    sandbox.write_text("doc2.txt", "Just a regular cat", notify=False)
    sandbox.write_text("sub/doc3.txt", "Found ISyCo here too", notify=False)

    results = sandbox.search_text("ISyCo")
    assert len(results) == 2
    matched_files = {r["file"] for r in results}
    assert "doc1.txt" in matched_files
    assert "sub/doc3.txt" in matched_files


def test_sandbox_delete(tmp_path: Path):
    sandbox_dir = tmp_path / "sandbox"
    sandbox = CompanionSandbox(sandbox_dir)

    sandbox.write_text("temp.txt", "remove me", notify=False)
    assert sandbox.delete_file("temp.txt", notify=False) is True
    assert (sandbox_dir / "temp.txt").exists() is False
    assert sandbox.delete_file("temp.txt", notify=False) is False
