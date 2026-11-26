"""Adapter registry + studio config. `studio.json` (or $STUDIO_CONFIG) picks adapters by name.

    plugins.register("trends", "my_vendor", MyTrendSource)
    plugins.get("trends")            # instance chosen by studio.json adapters.trends
"""
import json
import os

from ..core import ROOT
from . import ports

PORTS = {"trends": ports.TrendSource, "renderer": ports.Renderer, "probe": ports.MediaProbe,
         "metrics": ports.MetricsStore, "runtime": ports.AgentRuntime}

DEFAULTS = {
    "channel": "Signal & Story",
    "adapters": {"trends": "google_trends", "renderer": "shorts_pipeline", "probe": "ffmpeg",
                 "metrics": "jsonl", "runtime": "openai_agents"},
    # Extra trace destinations besides the local trace.jsonl (which is always written).
    "trace_exporters": ["openai"],
    # Which shorts.ai role powers each crew member (models + prices per role live in ai.json).
    "crew_roles": {"showrunner": "editorial", "producer": "editorial", "writer": "creative", "critic": "judge",
                   "director": "craft", "sound": "craft", "cold_viewer": "fast", "evolver": "judge",
                   "engineer": "code"},
    # Vendor-neutral voice personas -> voice ids of the configured speech provider.
    "voices": {"openai": {"authoritative": "cedar", "warm": "marin", "storyteller": "ballad",
                          "energetic": "verse", "playful": "coral"}},
    "thumbnail": True,
    "evolution_dir": "evolution",
    "explore_rate": 0.25,
    "options": {"jsonl": {"path": "runs/metrics.jsonl"}},
    "region": "US",
    # One folder per run (layout in shorts/runs.py); memory.jsonl is the index of all runs.
    "runs_dir": "runs",
    "memory": "runs/memory.jsonl",
    "playbooks_dir": "shorts/studio/playbooks",
    # Unit economics guardrails, enforced per run (the ai registry still enforces the daily cap).
    "run_budget_usd": 0.60,
    # Writers' room (negotiation.py): at most max_revisions writer/critic rounds; stop early when a round
    # gains less than min_revision_gain; a clean near miss within arbitration_band goes to the producer.
    "max_revisions": 2,
    "min_revision_gain": 0.2,
    "min_critic_score": 7.0,
    "arbitration_band": 0.75,
    # Publishing limits (seconds). The runtime ceiling is the smallest max_s across target_platforms.
    # Instagram allows longer Reels, but ones over 3 min are not recommended to non-followers;
    # Facebook's Reels publishing API accepts 3-90 s (manual uploads have no cap).
    "platforms": {"youtube_shorts": {"min_s": 1, "max_s": 180}, "instagram_reels": {"min_s": 3, "max_s": 180},
                  "facebook_reels": {"min_s": 3, "max_s": 90}, "tiktok": {"min_s": 3, "max_s": 600}},
    "target_platforms": ["youtube_shorts", "instagram_reels", "facebook_reels"],
    "duration_headroom_s": 6,   # narration target stays this far under the ceiling (intro/outro tail)
    # Hard delivery gates: a video failing any of these is never marked deliverable. The maximum
    # duration and word counts come from the platform window (see studio/length.py).
    "gates": {"min_duration_s": 15, "width": 1080, "height": 1920,
              "min_audio_mean_db": -40, "max_silent_ratio": 0.35, "max_black_ratio": 0.05,
              "min_alignment_ratio": 0.85,
              # Warn-only: shots the footage judge scored below this are logged as lessons, not blocked.
              "min_footage_fit": 5},
}

def read_json(path):
    with open(path) as f:
        return json.load(f)


_ADAPTERS = {name: {} for name in PORTS}
_state = {"config": None, "instances": {}}


def register(port, name, cls):
    if port not in PORTS:
        raise KeyError(f"Unknown port '{port}'; ports: {sorted(PORTS)}")
    if not issubclass(cls, PORTS[port]):
        raise TypeError(f"{cls.__name__} must subclass {PORTS[port].__name__}")
    _ADAPTERS[port][name] = cls
    _state["instances"].pop(port, None)


def _merge(base, override):
    out = dict(base)
    for k, v in override.items():
        out[k] = _merge(out[k], v) if isinstance(v, dict) and isinstance(out.get(k), dict) else v
    return out


def configure(config=None):
    if config is None:
        path = os.environ.get("STUDIO_CONFIG") or os.path.join(ROOT, "studio.json")
        config = read_json(path) if os.path.exists(path) else {}
    _state.update(config=_merge(DEFAULTS, config), instances={})
    return _state["config"]


def config():
    return _state["config"] or configure()


def path(p):
    return p if os.path.isabs(p) else os.path.join(ROOT, p)


def get(port):
    if port not in _state["instances"]:
        from . import adapters  # noqa: F401  registers the built-in adapters
        name = config()["adapters"][port]
        if port == "runtime" and name == "openai_agents":
            try:
                import agents  # noqa: F401
            except ImportError:
                name = "registry"
        if name not in _ADAPTERS[port]:
            raise KeyError(f"No '{port}' adapter named '{name}'; registered: {sorted(_ADAPTERS[port])}")
        _state["instances"][port] = _ADAPTERS[port][name](config()["options"].get(name, {}))
    return _state["instances"][port]


_EXPORTERS = {}


def register_exporter(name, factory):
    _EXPORTERS[name] = factory


def exporters():
    """Trace exporters named in config; ones whose dependency is missing are skipped with a note."""
    from . import adapters  # noqa: F401
    out, skipped = [], []
    for name in config()["trace_exporters"]:
        if name not in _EXPORTERS:
            skipped.append(f"{name}: not registered")
            continue
        try:
            if name == "openai":
                import agents  # noqa: F401
            out.append(_EXPORTERS[name]())
        except ImportError as e:
            skipped.append(f"{name}: {e}")
    return out, skipped
