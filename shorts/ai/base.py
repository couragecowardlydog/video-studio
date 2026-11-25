"""Provider-neutral AI interfaces. Pipeline code depends on these, never on a vendor API.

A provider implements any subset of the capability methods; unsupported ones raise
Unsupported. Each call returns its own Usage so the registry can meter cost uniformly.
"""
from dataclasses import dataclass, field


class AIError(RuntimeError):
    """A provider call failed (HTTP error, refusal, truncated or invalid output)."""


class Unsupported(AIError):
    """The configured provider does not offer this capability."""


class BudgetExceeded(AIError):
    """A configured spending or call cap would be exceeded."""


@dataclass
class Usage:
    input_tokens: int = 0
    cached_input_tokens: int = 0
    output_tokens: int = 0
    search_calls: int = 0
    characters: int = 0
    audio_seconds: float = 0.0
    audio_input_tokens: int = 0     # billed at the model's audio rates, not included in input/output_tokens
    audio_output_tokens: int = 0


@dataclass
class TextResult:
    text: str
    data: object = None             # parsed JSON when a schema was requested
    usage: Usage = field(default_factory=Usage)


@dataclass
class Source:
    url: str
    title: str = ""


@dataclass
class SearchResult:
    answer: str
    sources: list
    queries: list
    usage: Usage = field(default_factory=Usage)


@dataclass
class EmbedResult:
    vectors: list
    usage: Usage = field(default_factory=Usage)


@dataclass
class SpeechResult:
    audio: bytes
    format: str
    usage: Usage = field(default_factory=Usage)
    transcript: str = ""            # what the model says it spoke, when the provider reports it


@dataclass
class ImageResult:
    image: bytes
    format: str
    usage: Usage = field(default_factory=Usage)


@dataclass
class ModerationResult:
    flagged: bool
    categories: list                # names of flagged categories
    scores: dict = field(default_factory=dict)
    usage: Usage = field(default_factory=Usage)


class Provider:
    """Base class for adapters. `options` comes from ai.json providers.<name>."""
    name = "base"

    def __init__(self, options):
        self.options = options

    def generate(self, model, prompt, *, system=None, schema=None, schema_name="result",
                 max_output_tokens=None, reasoning=None, images=None, image_detail="auto"):
        """`images`: optional JPEG/PNG bytes shown to the model with the prompt (vision)."""
        raise Unsupported(f"{self.name}: text generation")

    def embed(self, model, texts, *, dimensions=None):
        raise Unsupported(f"{self.name}: embeddings")

    def speak(self, model, text, *, voice, instructions="", speed=None, format="wav"):
        raise Unsupported(f"{self.name}: speech")

    def search(self, model, query, *, allowed_domains=None, blocked_domains=None, country=None,
               context_size="low"):
        raise Unsupported(f"{self.name}: web search")

    def image(self, model, prompt, *, size="1024x1536", quality="medium", format="png"):
        raise Unsupported(f"{self.name}: image generation")

    def moderate(self, model, text):
        raise Unsupported(f"{self.name}: moderation")
