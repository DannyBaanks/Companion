"""Voice and dialogue adapter connecting AI providers to the Companion event pipeline."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from ..protocol import new_event
from ..queue import append_jsonl
from ..personality import PersonalityStore
from ..providers import ProviderClient, ProviderConfig, ProviderError, get_preset


def ask_companion(
    prompt: str,
    root: Path,
    *,
    provider_name: str = "nvidia",
    model: str | None = None,
    companion_id: str | None = None,
    dry_run: bool = False,
    emit_events: bool = True,
) -> str:
    """Send prompt to the configured AI provider and route dialogue to the pet window.

    Flow:
    1. Post 'thinking' state event to inbox.jsonl.
    2. Query provider (NVIDIA NIM, GUS local, OpenAI, etc.).
    3. Post 'say' event with the response and reset state to 'idle'.
    """
    inbox = root / "inbox.jsonl"
    personality = PersonalityStore(root).load()

    system_prompt = (
        f"You are {companion_id or 'Companion'}, a responsive desktop companion pet. "
        f"Tone: {personality.tone}. "
        "Keep responses very brief (1 to 2 sentences max). "
        "Do not use markdown headers or shell code blocks. "
        "Be expressive and conversational."
    )

    if emit_events and root.exists():
        append_jsonl(inbox, new_event("state", value="thinking", agent="voice", companion_id=companion_id))

    if dry_run:
        reply = f"¡Miau! ({provider_name}) Entendí: {prompt}"
        if emit_events and root.exists():
            append_jsonl(inbox, new_event("say", text=reply, ttl=8.0, agent="voice", companion_id=companion_id))
            append_jsonl(inbox, new_event("state", value="idle", agent="voice", companion_id=companion_id))
        return reply

    preset = get_preset(provider_name)
    config = ProviderConfig.from_dict({
        "provider": preset.name,
        "base_url": preset.base_url,
        "model": model or preset.default_model,
    }, root=root)

    client = ProviderClient(config)

    try:
        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": prompt},
        ]
        reply = client.chat_completion(messages, max_tokens=120)
    except Exception as exc:
        if emit_events and root.exists():
            err_msg = f"{personality.error_prefix} {exc}"
            append_jsonl(inbox, new_event("say", text=err_msg[:120], ttl=8.0, agent="voice", companion_id=companion_id))
            append_jsonl(inbox, new_event("state", value="error", agent="voice", companion_id=companion_id))
        raise

    if emit_events and root.exists():
        append_jsonl(inbox, new_event("say", text=reply, ttl=10.0, agent="voice", companion_id=companion_id))
        append_jsonl(inbox, new_event("state", value="idle", agent="voice", companion_id=companion_id))

    return reply
