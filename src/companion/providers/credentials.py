"""Credential resolution and secret redaction for AI providers."""

from __future__ import annotations

import os
import re
from pathlib import Path
from typing import Any

from .catalog import get_preset

# Pattern matching common API keys: nvapi-*, sk-*, isy_*
_SECRET_PATTERN = re.compile(
    r"(?i)\b(?:sk|nvapi|isy)[-_][A-Za-z0-9._-]{10,}\b"
)


def redact_secrets(text: str) -> str:
    """Replace sensitive keys/tokens with [REDACTED]."""
    if not text:
        return text
    return _SECRET_PATTERN.sub("[REDACTED]", text)


def resolve_api_key(
    provider_name: str,
    root: Path | None = None,
    explicit_key: str | None = None,
) -> str | None:
    """Resolve API key for the given provider without exposing it.

    Lookup hierarchy:
    1. Explicit key parameter (if provided and non-empty)
    2. Primary environment variable (e.g. NVIDIA_NIM_API_KEY, OPENAI_API_KEY)
    3. Provider-specific alias env vars (e.g. NVAPI_KEY)
    4. Companion data root key files (e.g. root/NVAPI.txt)
    5. User config dir (~/.config/companion/NVAPI.txt)
    6. Sibling ISyCo key stores (~/.config/isycode/NVAPI.txt)
    """
    if explicit_key and explicit_key.strip():
        return explicit_key.strip()

    preset = get_preset(provider_name)
    key_env = preset.key_env

    # 1. Environment variable
    if key_env and os.environ.get(key_env):
        val = os.environ[key_env].strip()
        if val:
            return val

    # 2. Aliases for NVIDIA NIM
    if preset.name == "nvidia":
        for alias in ("NVAPI_KEY", "NVIDIA_API_KEY"):
            if os.environ.get(alias):
                val = os.environ[alias].strip()
                if val:
                    return val

    # 3. Search key files on disk
    search_paths: list[Path] = []
    if root:
        search_paths.extend([
            root / "NVAPI.txt" if preset.name == "nvidia" else root / f"{preset.name}.key",
            root / "keys" / "NVAPI.txt" if preset.name == "nvidia" else root / "keys" / f"{preset.name}.key",
        ])

    # XDG or user home
    xdg_config = Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config"))
    if preset.name == "nvidia":
        search_paths.extend([
            xdg_config / "companion" / "NVAPI.txt",
            xdg_config / "isycode" / "NVAPI.txt",  # Shared ISyCo ecosystem key
            Path.home() / ".companion" / "NVAPI.txt",
        ])
    else:
        search_paths.extend([
            xdg_config / "companion" / f"{preset.name}.key",
            Path.home() / ".companion" / f"{preset.name}.key",
        ])

    for candidate in search_paths:
        try:
            if candidate.is_file():
                content = candidate.read_text(encoding="utf-8").strip()
                if content:
                    return content
        except OSError:
            continue

    return None
