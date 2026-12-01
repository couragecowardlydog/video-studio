"""Adapter registry + studio config. `studio.json` (or $STUDIO_CONFIG) picks adapters by name.

    plugins.register("trends", "my_vendor", MyTrendSource)
    plugins.get("trends")            # instance chosen by studio.json adapters.trends
"""
import contextlib
import json
import os

from ..core import ROOT
from . import ports

PORTS = {"trends": ports.TrendSource, "renderer": ports.Renderer, "probe": ports.MediaProbe,
         "metrics": ports.MetricsStore, "runtime": ports.AgentRuntime, "narrator": ports.Narrator,
         "publisher": ports.Publisher, "insights": ports.InsightsSource}

DEFAULTS = {
    "channel": "Signal & Story",
    # The host says who they are once, the way creator-led news does: "after_hook" (one short line
    # right after the opening sentence - the hook is never spent on a greeting), "end", or "off".
    "host_sign_on": "after_hook",
    "adapters": {"trends": "google_trends", "renderer": "shorts_pipeline", "probe": "ffmpeg",
                 "metrics": "jsonl", "runtime": "openai_agents", "narrator": "shorts_narration",
                 "publisher": "facebook_reels", "insights": "facebook_reels"},
    # Extra trace destinations besides the local trace.jsonl (which is always written).
    "trace_exporters": ["openai"],
    # Which shorts.ai role powers each crew member (models + prices per role live in ai.json).
    "crew_roles": {"showrunner": "editorial", "producer": "editorial", "fact_desk": "judge",
                   "story_editor": "editorial", "writer": "creative", "critic": "judge",
                   "director": "craft", "sound": "craft", "cold_viewer": "fast", "evolver": "judge",
                   "engineer": "code", "researcher": "research", "executive_producer": "editorial",
                   "retrospective": "judge", "capability_scout": "editorial", "publicist": "craft", "analyst": "judge"},
    # Vendor-neutral voice personas -> voice ids of the configured speech provider.
    "voices": {"openai": {"authoritative": "cedar", "warm": "marin", "storyteller": "ballad",
                          "energetic": "verse", "playful": "coral"}},
    "thumbnail": True,
    # Publishing (publish.py): after a video is delivered it is posted with a title, description, hashtags and
    # place written for the story's audience. `mode`: "PUBLISHED" posts it, "DRAFT" leaves it for review in the
    # Page's drafts. ai_disclosure sets the platform's own AI label (off by default; Meta asks for it on realistic
    # synthetic media, so turning it on is the safer setting); it is not text in the post. `places` maps a place name to the platform's place-page id (the platform's
    # place search is closed to apps, so ids are supplied). Set enabled false to never post.
    "publish": {"enabled": True, "mode": "PUBLISHED", "ai_disclosure": False, "max_hashtags": 5,
                "channel_hashtag": "SignalAndStory", "places": {}, "sources_in_description": 3,
                "graph_version": "v27.0", "max_reel_s": 90,
                # Environment variables holding the Page's credentials; a page (pages.py) names its own.
                "page_id_env": "META_PAGE_ID", "token_env": "META_PAGE_TOKEN",
                "graph_url": "https://graph.facebook.com"},
    # Where the dashboard stores the Facebook credentials it connects (git-ignored).
    "env_file": ".env",
    # Pages (pages.py): one JSON file per channel. `page` is the active page's profile while a run works for it.
    "pages_dir": "pages",
    "page": None,
    # Opt-in research/download tool only; unverified Google images never enter the render automatically.
    "google_images": {"enabled": False, "output_dir": "media/google_images"},
    # When the picture editor needs a graphic no template draws, the engineer builds it during the run
    # (new files in shorts/graphics/generated/ only, test-proven, auto-rolled back on failure).
    "graphics_builder": {"enabled": True},
    "evolution_dir": "evolution",
    "explore_rate": 0.25,
    "options": {"jsonl": {"path": "runs/metrics.jsonl"}},
    "region": "US",
    # One folder per run (layout in shorts/runs.py); memory.jsonl is the index of all runs.
    "runs_dir": "runs",
    "memory": "runs/memory.jsonl",
    "playbooks_dir": "shorts/studio/playbooks",
    # "scripted": the stages in a fixed newsroom order (crew.py). "autonomous": an executive producer
    # agent runs the newsroom, calling the stages as tools in whatever order the story needs, looping back
    # when the evidence says so, and deciding when the video is done (newsroom/autonomous.py). The bounds
    # below are runaway guards, not story limits: max_turns of the producer's model, the wall clock, and
    # how often an identical call with no new work in between is refused. "lean": the standard-work
    # production line (lean.py): one pass per step, stop the line on a defect, build nothing mid-video.
    "orchestration": "scripted",
    # The lean line. `overrides` are laid over the config for lean runs only; approve_script stops the line
    # for a human OK of the script (cheapest gate: before voice and render). A step that costs more than
    # andon_ratio x its standard (and more than andon_min_usd over it) stops the line for review.
    "lean": {"approve_script": True, "andon_ratio": 2.0, "andon_min_usd": 0.03,
             "overrides": {"max_revisions": 0, "research_follow_ups": 1, "run_budget_usd": None,
                           "researcher": {"searches_per_desk": 3, "max_turns": 10, "fact_desk_dispatch": False},
                           "graphics_builder": {"enabled": False},
                           "learning": {"retrospective": False}, "agent_tools": {"enabled": False}}},
    "executive_producer": {"max_turns": 120, "wall_clock_s": 5400, "repeat_limit": 1},
    # Team evolution (docs/STUDIO.md). After every run a retrospective agent blames the agent at fault and
    # writes it a lesson (lessons.py); the next runs show each agent its lessons_per_agent most relevant
    # ones, and lessons that lower fitness are retired.
    "learning": {"retrospective": True, "lessons": True, "lessons_per_agent": 4},
    # Audience feedback loop (docs/LEARNING.md). Published posts are read back at each `snapshots` age
    # (hours), stored append-only in `store` (null: insights.jsonl in runs_dir); a post teaches the studio once
    # mature (performance.py). `sync` runs it on the dashboard's autopilot loop. `live_per_hour`: live reads of
    # one post per hour.
    "insights": {"sync": True, "store": None, "snapshots": {"24h": 24, "72h": 72, "7d": 168},
                 "live_per_hour": 1, "review": True, "live_per_review": 3},
    # Read-only audience tools (shorts/studio/toolkit/) each agent may call while it works: what past posts
    # did with real viewers. Off in lean runs and on runtimes that cannot call tools; calls_per_turn caps
    # each agent turn. The token never reaches an agent: tools return normalised numbers only.
    "agent_tools": {"enabled": True, "calls_per_turn": 6,
                    "agents": {"analyst": ["page_performance", "top_leaks", "compare_posts", "refresh_insights",
                                           "search_lessons"],
                               "showrunner": ["search_past_runs", "page_performance"],
                               "writer": ["best_hooks", "top_leaks"], "story_editor": ["best_hooks"],
                               "publicist": ["past_post_copy"], "retrospective": ["search_lessons"]}},
    # The executive producer can define and consult new specialists mid-run (specialists.py); tools come
    # from the existing allowlist only. max_turns / searches bound each consultation.
    "specialists": {"enabled": True, "max_turns": 16, "searches": 10},
    # Before anything is built, the scout climbs reuse -> registry block -> package -> build -> decline
    # (capability.py) and records its decision in evolution/decisions/.
    "capability_scout": {"enabled": True, "registry_search": True, "package_lookup": True},
    # Safe open-source adoption (adopt.py): license allowlist (no copyleft), recency and size checks, audit,
    # sandbox install + import test, then a pin in requirements-evolved.txt (npm: --save-exact).
    "adoption": {"enabled": True,
                 "licenses": ["MIT", "BSD", "Apache", "ISC", "PSF", "Python", "Unlicense", "0BSD", "Zlib"],
                 "max_age_days": 730, "max_size_mb": 60, "requirements": "requirements-evolved.txt"},
    # The lab (lab.py): template building and run reviews happen here, on their own budget, never inside a video.
    "lab": {"build_budget_usd": 1.0, "max_failed_attempts": 2},
    # Engineer-built tools in shorts/studio/toolkit/ the producer can request_tool / use_tool.
    "toolkit": {"enabled": True},
    # Eval set (eval_set.py): judged runs are frozen as cases (up to max_cases); challengers are replayed on
    # on_propose cases and retired when they regress by more than max_regression.
    "eval": {"autofreeze": True, "max_cases": 40, "required_for_promotion": False, "max_regression": 0.3,
             "on_propose": 3},
    # Unit economics guardrails, enforced per run (the ai registry still enforces the daily cap).
    "run_budget_usd": 0.60,
    # Writers' room (negotiation.py): at most max_revisions writer/critic rounds; stop early when a round
    # gains less than min_revision_gain; a clean near miss within arbitration_band goes to the producer.
    "max_revisions": 2,
    # Follow-up research: the fact desk names its gaps and new desks search them, until it has none or a
    # round answers nothing new. This is only a safety ceiling on rounds (null = no ceiling).
    "research_follow_ups": 3,
    # Researchers (team/researcher.py). mode "agent": a tool-using agent per desk that searches
    # (search_roles in order: Tavily, then OpenAI hosted search), reads pages and follows leads; the fact
    # desk can dispatch more researchers itself (fact_desk_dispatch). mode "hosted": one hosted search per
    # desk. max_turns are model turns per agent run (tool rounds), a safety bound, not a story limit.
    # searches_per_desk is a cost guard the agent can see (~$0.008 per Tavily search; null = no cap).
    "researcher": {"mode": "agent", "search_roles": ["search", "search_hosted"], "max_turns": 24,
                   "searches_per_desk": 10, "parallel_desks": 5, "fact_desk_dispatch": True,
                   "fact_desk_max_turns": 16},
    "min_revision_gain": 0.2,
    "min_critic_score": 7.0,
    "arbitration_band": 0.75,
    # Upload windows (seconds) per platform. Advisory only: a story is never cut or rejected for length;
    # the report says which target platforms accept the finished file as-is.
    # Instagram allows longer Reels, but ones over 3 min are not recommended to non-followers;
    # Facebook's Reels publishing API accepts 3-90 s (manual uploads have no cap).
    "platforms": {"youtube_shorts": {"min_s": 1, "max_s": 180}, "instagram_reels": {"min_s": 3, "max_s": 180},
                  "facebook_reels": {"min_s": 3, "max_s": 90}, "tiktok": {"min_s": 3, "max_s": 600}},
    "target_platforms": ["youtube_shorts", "instagram_reels", "facebook_reels"],
    "duration_headroom_s": 6,   # intro/outro tail added to the narration when estimating the file length
    # Hard delivery gates: a video failing any of these is never marked deliverable. Duration is not
    # one of them (see studio/length.py).
    "gates": {"width": 1080, "height": 1920,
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


@contextlib.contextmanager
def overlay(overrides):
    """Lay `overrides` over the active config for the duration of the block (a mode's own settings)."""
    before = config()
    _state["config"] = _merge(before, overrides)
    try:
        yield _state["config"]
    finally:
        _state["config"] = before


def save_local(changes):
    """Persist `changes` into the local studio.json (the file `configure` reads) and apply them to the live config."""
    target = os.environ.get("STUDIO_CONFIG") or os.path.join(ROOT, "studio.json")
    saved = read_json(target) if os.path.exists(target) else {}
    with open(f"{target}.tmp", "w") as f:
        json.dump(_merge(saved, changes), f, indent=2)
    os.replace(f"{target}.tmp", target)
    _state["config"] = _merge(config(), changes)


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
