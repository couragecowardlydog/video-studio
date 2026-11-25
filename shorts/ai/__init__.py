"""Swappable AI layer: roles in ai.json map to provider adapters (see registry.py)."""
from .base import (AIError, BudgetExceeded, EmbedResult, ImageResult, ModerationResult, Provider, SearchResult,
                   Source, SpeechResult, TextResult, Unsupported, Usage)
from .registry import (configure, embedder, imager, moderator, record_usage, register_provider, role_settings,
                       spent_today, speech, text, web_search)
