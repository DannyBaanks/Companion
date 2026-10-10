"""Standard library HTTP client for OpenAI-compatible and NVAPI endpoints."""

from __future__ import annotations

import json
import urllib.error
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .catalog import get_preset
from .credentials import redact_secrets, resolve_api_key


class ProviderError(RuntimeError):
    """Raised when an AI provider call fails."""


@dataclass
class ProviderConfig:
    provider: str = "nvidia"
    base_url: str | None = None
    model: str | None = None
    api_key: str | None = None
    timeout: float = 15.0

    @classmethod
    def from_dict(cls, data: dict[str, Any], root: Path | None = None) -> "ProviderConfig":
        p_name = str(data.get("provider", "nvidia")).strip().lower()
        preset = get_preset(p_name)
        base_url = str(data.get("base_url") or preset.base_url).rstrip("/")
        model = str(data.get("model") or preset.default_model)
        explicit_key = data.get("api_key")
        api_key = resolve_api_key(
            provider_name=p_name,
            root=root,
            explicit_key=str(explicit_key) if explicit_key else None,
        )
        timeout = float(data.get("timeout", 15.0))
        return cls(
            provider=p_name,
            base_url=base_url,
            model=model,
            api_key=api_key,
            timeout=timeout,
        )


class ProviderClient:
    """Synchronous, lightweight client using Python standard library urllib."""

    def __init__(self, config: ProviderConfig):
        self.config = config
        preset = get_preset(config.provider)
        self.base_url = (config.base_url or preset.base_url).rstrip("/")
        self.model = config.model or preset.default_model
        self.api_key = config.api_key or resolve_api_key(preset.name)
        self.timeout = config.timeout

    def chat_completion(
        self,
        messages: list[dict[str, str]],
        *,
        temperature: float = 0.7,
        max_tokens: int = 150,
    ) -> str:
        """Call /chat/completions and return generated text."""
        preset = get_preset(self.config.provider)
        if preset.key_required and not self.api_key:
            raise ProviderError(
                f"Missing API key for provider '{self.config.provider}'. "
                f"Set {preset.key_env} or place NVAPI.txt in companion data root."
            )

        url = f"{self.base_url}/chat/completions"
        payload = {
            "model": self.model,
            "messages": messages,
            "temperature": temperature,
            "max_tokens": max_tokens,
        }
        data = json.dumps(payload).encode("utf-8")

        headers = {
            "Content-Type": "application/json",
            "User-Agent": "OpenAgentCompanion/1.1.0",
        }
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"

        req = urllib.request.Request(url, data=data, headers=headers, method="POST")

        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                raw_body = resp.read().decode("utf-8")
        except urllib.error.HTTPError as exc:
            err_body = ""
            try:
                err_body = exc.read().decode("utf-8")
                parsed = json.loads(err_body)
                err_body = parsed.get("error", {}).get("message", err_body)
            except Exception:
                pass
            msg = f"HTTP {exc.code}: {err_body or exc.reason}"
            raise ProviderError(redact_secrets(msg)) from exc
        except urllib.error.URLError as exc:
            msg = f"Network connection failed: {exc.reason}"
            raise ProviderError(redact_secrets(msg)) from exc
        except TimeoutError as exc:
            raise ProviderError(f"Request timed out after {self.timeout}s") from exc
        except OSError as exc:
            raise ProviderError(redact_secrets(f"OS/Network error: {exc}")) from exc

        try:
            body = json.loads(raw_body)
            choices = body.get("choices", [])
            if not choices:
                raise ProviderError("Empty choices received from provider")
            content = choices[0].get("message", {}).get("content", "")
            return content.strip()
        except (json.JSONDecodeError, KeyError, IndexError) as exc:
            raise ProviderError(f"Malformed response JSON from provider: {exc}") from exc

    def check_health(self) -> tuple[bool, str]:
        """Test provider connectivity and credential validity without generating long text."""
        preset = get_preset(self.config.provider)
        if preset.key_required and not self.api_key:
            return False, f"Missing API key ({preset.key_env} or NVAPI.txt)"

        try:
            # Minimal 1-token test prompt
            test_messages = [{"role": "user", "content": "ping"}]
            reply = self.chat_completion(test_messages, max_tokens=2, temperature=0.0)
            return True, f"Connected to {preset.label} ({self.model})"
        except ProviderError as exc:
            return False, str(exc)
        except Exception as exc:
            return False, redact_secrets(str(exc))
