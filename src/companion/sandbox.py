"""Safe, bounded workspace sandbox for Open Agent Companion.

Conforms to the ISyCo / Companion security discipline:
1. Strict filesystem containment — all operations are jailed to the sandbox directory.
2. Zero path traversal — attempts to escape via '../' or symlinks raise SandboxSecurityError.
3. Zero shell execution — strictly no subprocess shell execution, no arbitrary command execution.
4. Companion event emission — actions can notify the desktop pet via inbox.jsonl.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .protocol import new_event
from .queue import append_jsonl


class SandboxSecurityError(PermissionError):
    """Raised when an operation attempts to escape or violate the sandbox boundary."""


class SandboxError(RuntimeError):
    """Raised when a sandbox filesystem operation fails."""


@dataclass
class FileEntry:
    path: str
    size: int
    is_dir: bool


class CompanionSandbox:
    """Bounded, jailed workspace for local companion tools and offline models."""

    def __init__(self, root: Path, *, companion_inbox: Path | None = None):
        self.root = root.resolve()
        self.inbox = companion_inbox
        self.root.mkdir(parents=True, exist_ok=True)

    def _resolve_safe(self, rel_path: str | Path) -> Path:
        """Resolve path and verify it stays strictly inside the sandbox root."""
        clean_rel = Path(rel_path)
        if clean_rel.is_absolute():
            # If absolute, verify it starts with root
            target = clean_rel.resolve()
        else:
            target = (self.root / clean_rel).resolve()

        try:
            # Python 3.9+ is_relative_to
            if not target.is_relative_to(self.root):
                raise SandboxSecurityError(f"Path escapes sandbox boundary: {rel_path}")
        except AttributeError:
            # Fallback for older semantics
            if not str(target).startswith(str(self.root)):
                raise SandboxSecurityError(f"Path escapes sandbox boundary: {rel_path}")

        return target

    def _notify_pet(self, message: str, *, state: str | None = None) -> None:
        """Optional event forwarder to Companion inbox.jsonl."""
        if not self.inbox or not self.inbox.parent.exists():
            return
        if state:
            append_jsonl(self.inbox, new_event("state", value=state, agent="sandbox"))
        if message:
            append_jsonl(self.inbox, new_event("say", text=message, agent="sandbox", ttl=6.0))

    def write_text(self, rel_path: str | Path, content: str, *, notify: bool = True) -> Path:
        """Safely write text content to a file inside the sandbox."""
        target = self._resolve_safe(rel_path)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding="utf-8")
        if notify:
            self._notify_pet(f"Archivo guardado: {target.name}", state="working")
        return target

    def read_text(self, rel_path: str | Path) -> str:
        """Safely read text content from a file inside the sandbox."""
        target = self._resolve_safe(rel_path)
        if not target.exists():
            raise SandboxError(f"File not found in sandbox: {rel_path}")
        if target.is_dir():
            raise SandboxError(f"Path is a directory, not a file: {rel_path}")
        return target.read_text(encoding="utf-8")

    def list_files(self, rel_dir: str | Path = "") -> list[FileEntry]:
        """List files and folders within a relative sandbox directory."""
        target = self._resolve_safe(rel_dir)
        if not target.exists():
            raise SandboxError(f"Directory not found in sandbox: {rel_dir}")
        if not target.is_dir():
            raise SandboxError(f"Path is not a directory: {rel_dir}")

        entries: list[FileEntry] = []
        for item in sorted(target.iterdir()):
            rel = str(item.relative_to(self.root)).replace("\\", "/")
            entries.append(
                FileEntry(
                    path=rel,
                    size=item.stat().st_size if item.is_file() else 0,
                    is_dir=item.is_dir(),
                )
            )
        return entries

    def delete_file(self, rel_path: str | Path, *, notify: bool = True) -> bool:
        """Safely delete a file inside the sandbox."""
        target = self._resolve_safe(rel_path)
        if not target.exists():
            return False
        if target.is_dir():
            raise SandboxError(f"Cannot delete directory using delete_file: {rel_path}")
        target.unlink()
        if notify:
            self._notify_pet(f"Archivo eliminado: {target.name}")
        return True

    def search_text(self, query: str, rel_dir: str | Path = "") -> list[dict[str, Any]]:
        """Search for a string across all text files in the sandbox."""
        target = self._resolve_safe(rel_dir)
        results: list[dict[str, Any]] = []
        if not target.exists() or not target.is_dir():
            return results

        for path in target.rglob("*"):
            if path.is_file():
                try:
                    text = path.read_text(encoding="utf-8", errors="ignore")
                    for line_no, line in enumerate(text.splitlines(), start=1):
                        if query in line:
                            rel = str(path.relative_to(self.root)).replace("\\", "/")
                            results.append({
                                "file": rel,
                                "line_number": line_no,
                                "match": line.strip(),
                            })
                except OSError:
                    continue
        return results
