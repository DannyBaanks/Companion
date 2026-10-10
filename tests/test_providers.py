"""Tests for companion.providers (NVIDIA NIM / NVAPI and OpenAI-compatible)."""

from __future__ import annotations

import io
import json
import urllib.error
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

from companion.providers import (
    PRESETS,
    ProviderClient,
    ProviderConfig,
    ProviderError,
    get_preset,
    redact_secrets,
    resolve_api_key,
)


def test_presets_exist():
    assert "nvidia" in PRESETS
    assert "openai" in PRESETS
    assert "ollama" in PRESETS
    assert "openrouter" in PRESETS

    nv = get_preset("nvidia")
    assert nv.name == "nvidia"
    assert "api.nvidia.com" in nv.base_url
    assert nv.key_env == "NVIDIA_NIM_API_KEY"

    ol = get_preset("ollama")
    assert ol.key_required is False


def test_redact_secrets():
    raw = "Failed with key nvapi-abc123def456ghi and token sk-proj-1234567890xyz"
    redacted = redact_secrets(raw)
    assert "nvapi-" not in redacted
    assert "sk-proj-" not in redacted
    assert "[REDACTED]" in redacted


def test_resolve_api_key(monkeypatch, tmp_path: Path):
    fake_home = tmp_path / "home"
    fake_home.mkdir()
    fake_xdg = tmp_path / "xdg"
    fake_xdg.mkdir()
    monkeypatch.setenv("HOME", str(fake_home))
    monkeypatch.setenv("XDG_CONFIG_HOME", str(fake_xdg))
    monkeypatch.setattr(Path, "home", lambda: fake_home)
    monkeypatch.delenv("NVIDIA_NIM_API_KEY", raising=False)
    monkeypatch.delenv("NVAPI_KEY", raising=False)
    monkeypatch.delenv("NVIDIA_API_KEY", raising=False)

    app_root = tmp_path / "companion_data"
    app_root.mkdir()

    # 1. Missing initially
    assert resolve_api_key("nvidia", root=app_root) is None

    # 2. In file in companion root
    key_file = app_root / "NVAPI.txt"
    key_file.write_text("nvapi-secret-key-123456\n", encoding="utf-8")
    assert resolve_api_key("nvidia", root=app_root) == "nvapi-secret-key-123456"

    # 3. In env overrides file
    monkeypatch.setenv("NVIDIA_NIM_API_KEY", "nvapi-env-key-999999")
    assert resolve_api_key("nvidia", root=app_root) == "nvapi-env-key-999999"


def test_provider_client_missing_key():
    config = ProviderConfig(provider="nvidia", api_key=None)
    client = ProviderClient(config)
    client.api_key = None

    with pytest.raises(ProviderError, match="Missing API key"):
        client.chat_completion([{"role": "user", "content": "hi"}])


def test_provider_client_success():
    config = ProviderConfig(
        provider="nvidia",
        api_key="nvapi-mock-key-123456",
        base_url="https://integrate.api.nvidia.com/v1",
        model="meta/llama-3.1-70b-instruct",
    )
    client = ProviderClient(config)

    fake_response = {
        "choices": [
            {
                "message": {
                    "role": "assistant",
                    "content": "¡Hola Danny! Aquí Malbolgato listo para compilar.",
                }
            }
        ]
    }
    raw_bytes = json.dumps(fake_response).encode("utf-8")

    mock_resp = MagicMock()
    mock_resp.read.return_value = raw_bytes
    mock_resp.__enter__.return_value = mock_resp

    with patch("urllib.request.urlopen", return_value=mock_resp) as mock_urlopen:
        result = client.chat_completion([{"role": "user", "content": "hola"}])
        assert "Malbolgato" in result
        mock_urlopen.assert_called_once()
        req = mock_urlopen.call_args[0][0]
        assert req.full_url == "https://integrate.api.nvidia.com/v1/chat/completions"
        assert req.headers["Authorization"] == "Bearer nvapi-mock-key-123456"


def test_provider_client_http_error():
    config = ProviderConfig(
        provider="nvidia",
        api_key="nvapi-test-key-123456",
    )
    client = ProviderClient(config)

    error_body = json.dumps({"error": {"message": "Invalid auth for nvapi-test-key-123456"}}).encode("utf-8")
    http_error = urllib.error.HTTPError(
        url="https://integrate.api.nvidia.com/v1/chat/completions",
        code=401,
        msg="Unauthorized",
        hdrs={},
        fp=io.BytesIO(error_body),
    )

    with patch("urllib.request.urlopen", side_effect=http_error):
        with pytest.raises(ProviderError) as exc_info:
            client.chat_completion([{"role": "user", "content": "test"}])
        assert "401" in str(exc_info.value)
        # Verify secret was redacted
        assert "nvapi-test-key-123456" not in str(exc_info.value)
        assert "[REDACTED]" in str(exc_info.value)
