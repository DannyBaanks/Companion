"""Provider catalog, credentials, and client for Open Agent Companion.

Enables companion voice and chatter using NVAPIs (NVIDIA NIM), local servers
(Ollama, llama.cpp), or standard OpenAI-compatible endpoints.
Adheres to the golden invariant: the engine decides and the model only speaks.
"""

from __future__ import annotations

from .catalog import PRESETS, ProviderPreset, get_preset
from .credentials import redact_secrets, resolve_api_key
from .client import ProviderClient, ProviderConfig, ProviderError

__all__ = [
    "PRESETS",
    "ProviderPreset",
    "get_preset",
    "redact_secrets",
    "resolve_api_key",
    "ProviderClient",
    "ProviderConfig",
    "ProviderError",
]
