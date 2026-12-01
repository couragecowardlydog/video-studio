"""Ports: the only contracts studio code depends on. Vendors live behind adapters.

AI text/speech/search/embeddings are already ported by `shorts.ai` (role registry). The ports
below cover everything else a run touches. Adapters register under a name and `studio.json`
selects them, so replacing a vendor is: write an adapter, register it, change one config key.
"""
from dataclasses import dataclass, field
from typing import Callable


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

    def preflight(self):
        """Cheap checks before any paid step: {"problems": [...] that make a render impossible, "warnings": [...]}."""
        return {"problems": [], "warnings": []}


@dataclass
class VoiceTrack:
    """The recorded narration ("the track") the picture edit is cut to. Times are measured, in seconds."""
    ok: bool
    audio_path: str = ""
    onsets: list = field(default_factory=list)      # start of each beat's line
    lines: list = field(default_factory=list)       # per line: [{"text", "s", "e"}] word timings
    speech_end: float = 0.0
    log: str = ""

    def beat_seconds(self):
        ends = self.onsets[1:] + [self.speech_end]
        return [round(max(0.0, e - s), 2) for s, e in zip(self.onsets, ends)]


class Narrator:
    """Records the voice track before the picture edit, into the run's build folder."""
    name = "base"

    def __init__(self, options=None):
        self.options = options or {}

    def record(self, story, build_dir):
        """story: {"narration": {...}, "beats": [{"vo", "delivery"?, "pause_before"?}]}. Returns VoiceTrack."""
        raise NotImplementedError


class MediaProbe:
    name = "base"

    def __init__(self, options=None):
        self.options = options or {}

    def inspect(self, video_path):
        """Return a MediaReport."""
        raise NotImplementedError


@dataclass
class PublishResult:
    ok: bool
    status: str                     # published | draft | skipped | failed
    post_id: str = ""
    url: str = ""
    format: str = ""                # how the platform took it, e.g. reel | video
    detail: str = ""


class Publisher:
    """Puts a finished video on a social platform with its title, description, tags and place."""
    name = "base"

    def __init__(self, options=None):
        self.options = options or {}

    def preflight(self):
        """Why publishing cannot work right now, without posting: {"problems": [...], "warnings": [...]}."""
        return {"problems": [], "warnings": []}

    def publish(self, video_path, meta, draft=False):
        """meta: {"title", "description", "place" (platform place id or ""), "duration_s", "ai_disclosure"}.
        Returns a PublishResult; must not raise for a platform refusal (report it as status "failed")."""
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


class InsightsSource:
    """Reads a published post's audience analytics from the platform. Read-only: never posts or edits."""
    name = "base"

    def __init__(self, options=None):
        self.options = options or {}

    def fetch(self, post_id):
        """The platform's insights payload {"data": [{"name", "values": [{"value"}]}]} for one of our posts,
        read with the active page's credentials. Raises on a platform refusal."""
        raise NotImplementedError


@dataclass
class AgentTool:
    """Vendor-neutral function tool; the runtime owns SDK conversion."""
    name: str
    description: str
    parameters: dict
    invoke: Callable[[dict], dict]


@dataclass
class AgentSpec:
    """A vendor-neutral agent definition: who it is, which AI role powers it, what it must return."""
    name: str
    role: str                       # shorts.ai role name (e.g. "creative", "judge", "fast")
    instructions: str
    schema: dict                    # strict JSON schema of the output
    schema_name: str = "result"
    tools: list[AgentTool] = field(default_factory=list)
    max_turns: int | None = None    # tool-using agents need more model turns than one-shot ones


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

    def can_use_tools(self, role):
        """Whether this runtime executes function tools for agents of `role` (config-given tools are only
        attached when it does, so a tool-less runtime keeps working)."""
        return False
