"""Ports: the only contracts studio code depends on. Vendors live behind adapters.

AI text/speech/search/embeddings are already ported by `shorts.ai` (role registry). The ports
below cover everything else a run touches. Adapters register under a name and `studio.json`
selects them, so replacing a vendor is: write an adapter, register it, change one config key.
"""
from dataclasses import dataclass, field


@dataclass
class Trend:
    topic: str
    traffic: str = ""
    headlines: list = field(default_factory=list)      # [{"title", "source", "date"}]
    region: str = ""


@dataclass
class RenderResult:
    ok: bool
    video_path: str = ""
    build_dir: str = ""
    log: str = ""
    duration_s: float = 0.0


@dataclass
class MediaReport:
    """Facts about a rendered file. All numbers are measured, never assumed."""
    exists: bool
    duration_s: float = 0.0
    width: int = 0
    height: int = 0
    has_video: bool = False
    has_audio: bool = False
    audio_mean_db: float = -120.0
    audio_max_db: float = -120.0
    silent_ratio: float = 1.0          # fraction of duration below the silence threshold
    black_ratio: float = 0.0           # fraction of duration that is black frames
    size_mb: float = 0.0


class TrendSource:
    name = "base"

    def __init__(self, options=None):
        self.options = options or {}

    def fetch(self, region="US", limit=10):
        """Return a list[Trend], each with recent headlines when available."""
        raise NotImplementedError

    def coverage(self, topic, region="US", limit=12):
        """Recent headlines for an explicit topic: [{"title", "source", "date"}]."""
        raise NotImplementedError


class Renderer:
    name = "base"

    def __init__(self, options=None):
        self.options = options or {}

    def render(self, story_path, run_dir):
        """Render a story JSON file into run_dir using the `shorts.runs` layout. Returns RenderResult."""
        raise NotImplementedError


class MediaProbe:
    name = "base"

    def __init__(self, options=None):
        self.options = options or {}

    def inspect(self, video_path):
        """Return a MediaReport."""
        raise NotImplementedError


class MetricsStore:
    """Where audience outcomes (views, retention, likes...) come from after publishing."""
    name = "base"

    def __init__(self, options=None):
        self.options = options or {}

    def record(self, run_id, metrics):
        raise NotImplementedError

    def all(self):
        """Return {run_id: metrics} (latest record per run wins)."""
        raise NotImplementedError


@dataclass
class AgentSpec:
    """A vendor-neutral agent definition: who it is, which AI role powers it, what it must return."""
    name: str
    role: str                       # shorts.ai role name (e.g. "creative", "judge", "fast")
    instructions: str
    schema: dict                    # strict JSON schema of the output
    schema_name: str = "result"


@dataclass
class AgentResult:
    data: dict
    text: str = ""
    cost_usd: float = 0.0


class AgentRuntime:
    """Executes one agent turn and returns schema-valid data. Must meter usage through shorts.ai."""
    name = "base"

    def __init__(self, options=None):
        self.options = options or {}

    def run(self, spec, prompt):
        raise NotImplementedError
