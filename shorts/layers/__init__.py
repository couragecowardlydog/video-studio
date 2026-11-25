"""Multi-layer video composition system.

Orchestrates narrative, visual, audio, text, and pacing layers to create
human-crafted, emotionally resonant storytelling.

Each layer is independent but coordinated through a shared timeline.
"""

from .narrative import NarrativeLayer
from .visual import VisualLayer
from .audio import AudioLayer
from .text import TextLayer
from .pacing import PacingLayer
from .orchestrator import LayerOrchestrator

__all__ = [
    "NarrativeLayer",
    "VisualLayer",
    "AudioLayer",
    "TextLayer",
    "PacingLayer",
    "LayerOrchestrator",
]
