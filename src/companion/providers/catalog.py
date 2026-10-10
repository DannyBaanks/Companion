"""Provider catalog and metadata for OpenAI-compatible endpoints."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class ProviderPreset:
    name: str
    label: str
    base_url: str
    default_model: str
    key_env: str
    key_required: bool = True
    description: str = ""


PRESETS: dict[str, ProviderPreset] = {
    "nvidia": ProviderPreset(
        name="nvidia",
        label="NVIDIA NIM (NVAPI)",
        base_url="https://integrate.api.nvidia.com/v1",
        default_model="meta/llama-3.1-70b-instruct",
        key_env="NVIDIA_NIM_API_KEY",
        key_required=True,
        description="NVIDIA NIM API catalog via NVAPI key",
    ),
    "openai": ProviderPreset(
        name="openai",
        label="OpenAI",
        base_url="https://api.openai.com/v1",
        default_model="gpt-4o-mini",
        key_env="OPENAI_API_KEY",
        key_required=True,
        description="Standard OpenAI API endpoint",
    ),
    "openrouter": ProviderPreset(
        name="openrouter",
        label="OpenRouter",
        base_url="https://openrouter.ai/api/v1",
        default_model="meta-llama/llama-3.1-8b-instruct",
        key_env="OPENROUTER_API_KEY",
        key_required=True,
        description="OpenRouter unified model routing",
    ),
    "groq": ProviderPreset(
        name="groq",
        label="Groq",
        base_url="https://api.groq.com/openai/v1",
        default_model="llama-3.1-8b-instant",
        key_env="GROQ_API_KEY",
        key_required=True,
        description="Groq high-speed inference",
    ),
    "ollama": ProviderPreset(
        name="ollama",
        label="Ollama (Local)",
        base_url="http://127.0.0.1:11434/v1",
        default_model="llama3.1:8b",
        key_env="OLLAMA_API_KEY",
        key_required=False,
        description="Local Ollama instance on port 11434",
    ),
    "local": ProviderPreset(
        name="local",
        label="Local / llama.cpp",
        base_url="http://127.0.0.1:8080/v1",
        default_model="local",
        key_env="LOCAL_API_KEY",
        key_required=False,
        description="Local llama.cpp or compatible server on port 8080",
    ),
}


def get_preset(name: str) -> ProviderPreset:
    """Return preset by name (case-insensitive) or a generic fallback."""
    key = name.strip().lower()
    if key in PRESETS:
        return PRESETS[key]
    return ProviderPreset(
        name=key,
        label=name,
        base_url="http://127.0.0.1:8080/v1",
        default_model="default",
        key_env=f"{key.upper()}_API_KEY",
        key_required=True,
        description=f"Custom provider: {name}",
    )
