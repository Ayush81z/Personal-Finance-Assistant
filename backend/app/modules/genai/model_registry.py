"""Groq model discovery, filtering and preferred-model selection.

The assistant never hardcodes a single model. Candidate models are configured
through settings and validated against Groq's live ``/models`` endpoint. Only
chat-capable, currently available models are selected, and the remaining
eligible candidates form the fallback chain.
"""

from __future__ import annotations

import time
from typing import Any

# Candidate chat models from the original requirements. These are preferences,
# not permanent dependencies: settings can override the list at any time.
DEFAULT_PREFERRED_MODELS: tuple[str, ...] = (
    "qwen/qwen3.8-27b",
    "openai/gpt-oss-20b",
    "openai/gpt-oss-120b",
    "llama-3.3-70b-versatile",
    "llama-3.1-8b-instant",
)

# Families that are not suitable for grounded, tool-using financial chat.
# This includes audio/speech-only families (TTS, transcription, voice) that
# Groq may expose on ``/models`` for the same API key but that are not chat
# completion models and can require separate org terms acceptance.
UNSUITABLE_MODEL_TOKENS: tuple[str, ...] = (
    "whisper",
    "tts",
    "playai",
    "playht",
    "orpheus",
    "canopylabs",
    "audio",
    "speech",
    "transcribe",
    "realtime",
    "guard",
    "moderation",
    "embed",
    "embedding",
    "rerank",
    "vision",
    "distil",
)

PREVIEW_TOKENS: tuple[str, ...] = ("preview", "experimental", "beta")


def is_model_eligible(
    model: dict[str, Any],
    *,
    allow_preview: bool = False,
) -> bool:
    """Return True when a Groq model entry is active and suitable for chat/tools."""
    model_id = str(model.get("id") or "").strip()
    if not model_id:
        return False
    if model.get("active") is False:
        return False

    lowered = model_id.lower()
    if any(token in lowered for token in UNSUITABLE_MODEL_TOKENS):
        return False
    if not allow_preview and any(token in lowered for token in PREVIEW_TOKENS):
        return False

    # Prefer Groq's own capability metadata when present. Only models that
    # accept text input and produce text output can serve grounded chat/report
    # completions; speech/audio-output models are not valid chat candidates.
    input_modalities = model.get("input_modalities")
    if isinstance(input_modalities, list) and input_modalities:
        if "text" not in [str(item).lower() for item in input_modalities]:
            return False
    output_modalities = model.get("output_modalities")
    if isinstance(output_modalities, list) and output_modalities:
        if "text" not in [str(item).lower() for item in output_modalities]:
            return False

    # Groq exposes context_window on most model entries. Reject small-context
    # entries that cannot hold grounded financial tool results plus a
    # completion budget (for example 4k-context models on free tiers).
    context_window = model.get("context_window")
    if isinstance(context_window, int) and context_window > 0 and context_window < 8192:
        return False
    return True


def rank_available_models(
    available_models: list[dict[str, Any]],
    preferred_models: list[str] | tuple[str, ...] | None = None,
    *,
    allow_preview: bool = False,
) -> list[str]:
    """Rank eligible live models: preferred order first, then other eligible chat models."""
    preferred = list(preferred_models or DEFAULT_PREFERRED_MODELS)
    eligible: list[str] = []
    for model in available_models:
        if not isinstance(model, dict):
            continue
        if not is_model_eligible(model, allow_preview=allow_preview):
            continue
        model_id = str(model.get("id")).strip()
        if model_id not in eligible:
            eligible.append(model_id)

    ranked: list[str] = [model for model in preferred if model in eligible]
    # If none of the configured preferences are currently available, fall back
    # deterministically to the remaining eligible chat models (prefer newer /
    # more capable large models over tiny ones by stable name sorting).
    for model_id in sorted(eligible, reverse=True):
        if model_id not in ranked:
            ranked.append(model_id)
    return ranked


class GroqModelRegistry:
    """Caches Groq's available model list and resolves an ordered fallback chain."""

    def __init__(
        self,
        client: Any,
        preferred_models: list[str] | tuple[str, ...] | None = None,
        *,
        allow_preview: bool = False,
        cache_ttl_seconds: int = 300,
        clock: Any = None,
    ) -> None:
        self._client = client
        self._preferred = list(preferred_models or DEFAULT_PREFERRED_MODELS)
        self._allow_preview = allow_preview
        self._cache_ttl = max(0, int(cache_ttl_seconds))
        self._clock = clock or time.monotonic
        self._cached_models: list[dict[str, Any]] | None = None
        self._cached_at: float = 0.0

    def clear_cache(self) -> None:
        self._cached_models = None
        self._cached_at = 0.0

    def get_available_models(self, *, force_refresh: bool = False) -> list[dict[str, Any]]:
        now = float(self._clock())
        if (
            not force_refresh
            and self._cached_models is not None
            and (self._cache_ttl == 0 or now - self._cached_at < self._cache_ttl)
        ):
            return list(self._cached_models)

        raw = self._client.list_models()
        if isinstance(raw, dict):
            entries = raw.get("data", [])
        else:
            entries = raw or []
        models = [entry for entry in entries if isinstance(entry, dict)]
        self._cached_models = models
        self._cached_at = now
        return list(models)

    def get_ranked_models(self, *, force_refresh: bool = False) -> list[str]:
        return rank_available_models(
            self.get_available_models(force_refresh=force_refresh),
            self._preferred,
            allow_preview=self._allow_preview,
        )

    @property
    def preferred_models(self) -> list[str]:
        return list(self._preferred)
