"""Tests for companion voice, sandbox, forge, and doctor extensions CLI."""

from __future__ import annotations

import json
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

from companion.cli import main
from companion.doctor import run_checks, Outcome


def test_cli_voice_dry_run(tmp_path: Path, capsys):
    ret = main(["--root", str(tmp_path), "voice", "Hola gatito", "--dry-run"])
    assert ret == 0
    out = capsys.readouterr().out
    assert "nvidia" in out
    assert "Hola gatito" in out

    # Verify inbox events were generated
    inbox = tmp_path / "inbox.jsonl"
    assert inbox.exists()
    lines = [json.loads(l) for l in inbox.read_text(encoding="utf-8").splitlines() if l.strip()]
    types = [l["type"] for l in lines]
    assert "state" in types
    assert "say" in types


def test_cli_sandbox_flow(tmp_path: Path, capsys):
    # 1. init
    assert main(["--root", str(tmp_path), "sandbox", "init"]) == 0
    capsys.readouterr()

    # 2. write
    assert main(["--root", str(tmp_path), "sandbox", "write", "test.txt", "Contenido en sandbox"]) == 0
    capsys.readouterr()

    # 3. read
    assert main(["--root", str(tmp_path), "sandbox", "read", "test.txt"]) == 0
    read_out = capsys.readouterr().out
    assert read_out == "Contenido en sandbox"

    # 4. list
    assert main(["--root", str(tmp_path), "sandbox", "list"]) == 0
    list_out = capsys.readouterr().out
    assert "test.txt" in list_out

    # 5. search
    assert main(["--root", str(tmp_path), "sandbox", "search", "sandbox"]) == 0
    search_out = capsys.readouterr().out
    assert "test.txt" in search_out

    # 6. delete
    assert main(["--root", str(tmp_path), "sandbox", "delete", "test.txt"]) == 0
    del_out = capsys.readouterr().out
    assert '"deleted": true' in del_out.lower()


def test_cli_forge_commands(tmp_path: Path, capsys):
    # 1. list
    assert main(["--root", str(tmp_path), "forge", "list"]) == 0
    list_out = capsys.readouterr().out
    assert "setup-nvapi" in list_out

    # 2. show
    assert main(["--root", str(tmp_path), "forge", "show", "setup-nvapi"]) == 0
    show_out = capsys.readouterr().out
    assert "NVIDIA NIM" in show_out

    # 3. propose
    assert main(["--root", str(tmp_path), "forge", "propose", "setup-nvapi"]) == 0
    prop_out = capsys.readouterr().out
    assert "resolve-credentials" in prop_out


def test_doctor_extensions(tmp_path: Path):
    # Without extensions -> 8 checks
    base_report = run_checks(tmp_path, include_extensions=False)
    assert len(base_report["checks"]) == 8

    # With extensions -> 10 checks (providers + sandbox)
    ext_report = run_checks(tmp_path, include_extensions=True)
    assert len(ext_report["checks"]) == 10
    sections = [c["section"] for c in ext_report["checks"]]
    assert "providers" in sections
    assert "sandbox" in sections
