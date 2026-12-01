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
    credits: float = 0.0            # vendor API credits (e.g. Tavily), billed at prices["<provider>:credits"]
    requests: int = 0               # model requests behind this ledger row (an agent run makes several)
    cache_write_30m_tokens: int = 0  # prompt-cache writes (part of input_tokens), billed 1.25x input
    cache_write_12h_tokens: int = 0  # ... and 2.5x input for the 12-hour lifetime


@dataclass
class TextResult:
    text: str
    data: object = None             # parsed JSON when a schema was requested
    usage: Usage = field(default_factory=Usage)


@dataclass
class Source:
    url: str
    title: str = ""
    snippet: str = ""               # the passage the search engine matched (agent-facing search only)
    published: str = ""


@dataclass
class SearchResult:
    answer: str
    sources: list
    queries: list
    usage: Usage = field(default_factory=Usage)


@dataclass
class Page:
    url: str
    content: str
    title: str = ""


@dataclass
class ExtractResult:
    pages: list                     # Page per URL that could be read
    failed: list                    # URLs that could not be read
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
               context_size="low", **options):
        """`options`: engine-specific knobs (topic, time_range, max_results); adapters ignore unknown ones."""
        raise Unsupported(f"{self.name}: web search")

    def extract(self, model, urls, *, query=None):
        """Read full pages (clean text) for the given URLs."""
        raise Unsupported(f"{self.name}: page extraction")

    def image(self, model, prompt, *, size="1024x1536", quality="medium", format="png"):
        raise Unsupported(f"{self.name}: image generation")

    def moderate(self, model, text):
        raise Unsupported(f"{self.name}: moderation")
