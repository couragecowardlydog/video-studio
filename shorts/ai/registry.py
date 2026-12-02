"""Role-based AI registry: pipeline code asks for a role ("fast", "smart", ...), config picks the vendor.

    from shorts import ai
    result = ai.text("fast").generate(prompt, schema=SCHEMA)
    vectors = ai.embedder().embed(["..."]).vectors

Config: ai.json at the project root (or $AI_CONFIG), merged over DEFAULTS. A role can be
switched without editing files: AI_ROLE_SMART=openai:gpt-5.4. Every call is appended to the
usage ledger with an estimated cost; daily_budget_usd and search.max_calls_per_run are enforced
before a call is made.
"""
import datetime
import hashlib
import json
import os
import threading

from .. import telemetry
from ..core import ROOT
from .base import AIError, BudgetExceeded, ExtractResult, Page, Provider, SearchResult, Source, Usage
from .kokoro import KokoroProvider
from .ollama import OllamaProvider
from .openai import OpenAIProvider
from .searxng import SearxngProvider
from .tavily import TavilyProvider

DEFAULTS = {
    "daily_budget_usd": 2.0,
    "ledger": "build/ai_usage.jsonl",
    "search_cache": "build/ai_search_cache",
    "providers": {"openai": {"api_key_env": "OPENAI_API_KEY"}, "tavily": {"api_key_env": "TAVILY_API_KEY"}},
    "roles": {
        # Right model for the job at the right price (see docs/STUDIO.md "Models"): small repeatable
        # work on the cheapest tier, the one-shot editorial calls on the stronger one. gpt-5/gpt-5-mini
        # shut down on 2026-12-11.
        "fast": {"provider": "openai", "model": "gpt-6-luna", "reasoning": "low"},
        "smart": {"provider": "openai", "model": "gpt-6.2-sol", "reasoning": "medium"},
        "embed": {"provider": "openai", "model": "text-embedding-3-small"},
        # Conversational speech models perform a script like a voice actor; /audio/speech TTS models
        # (gpt-4o-mini-tts) are deprecated and shut down on 2027-01-06.
        "speech": {"provider": "openai", "model": "gpt-realtime-2.1-mini"},
        # The researcher agent's search engine (tool): Tavily returns ranked pages with matched passages,
        # so the agent reads evidence and decides what to search next. model = search depth: "basic"
        # (1 credit) - the agent opens full pages for exact figures, so "advanced" (2) rarely pays.
        "search": {"provider": "tavily", "model": "basic", "max_calls_per_run": 60, "cache_hours": 12},
        # OpenAI's hosted web search (a model writes a cited answer): the legacy fixed desk loop, and the
        # researcher's fallback engine when the search role is unavailable.
        "search_hosted": {"provider": "openai", "model": "gpt-6-luna", "max_calls_per_run": 6, "cache_hours": 12},
        # The researcher agent's reasoning model: plans queries, reads pages, writes the cited notes.
        "research": {"provider": "openai", "model": "gpt-6-luna", "reasoning": "medium"},
        # Studio roles. A different model judges than writes, to limit self-preference bias.
        "creative": {"provider": "openai", "model": "gpt-6.1-terra", "reasoning": "medium"},   # writer
        "judge": {"provider": "openai", "model": "gpt-6.2-sol", "reasoning": "low"},           # critic, evolver
        "editorial": {"provider": "openai", "model": "gpt-6.2-sol", "reasoning": "medium"},    # showrunner, producer
        "craft": {"provider": "openai", "model": "gpt-6.1-terra", "reasoning": "low"},         # director, sound
        # Footage judge: scores stock-clip preview frames against the line they illustrate. Luna matched
        # Terra's top picks in a 12-shot bake-off at ~1/7 of the price (~$0.0005 per shot).
        "vision": {"provider": "openai", "model": "gpt-6-luna", "reasoning": "low", "detail": "high"},
        "code": {"provider": "openai", "model": "gpt-6.2-sol", "reasoning": "medium"},
        "image": {"provider": "openai", "model": "gpt-image-2.6-flare", "size": "1024x1536", "quality": "medium"},
        "moderation": {"provider": "openai", "model": "omni-moderation-latest"},
    },
    # Agent role briefs go in a developer message with this cache lifetime ("30m"/"12h"; empty = off):
    # GPT-6.2 bills top-level instructions uncached on every call. 12h survives the gap between scheduled reels.
    "prompt_cache": {"instructions_ttl": "12h"},
    # USD per 1M tokens (search_call: per call; audio_minute: per minute; audio_input/audio_output:
    # per 1M audio tokens).
    "prices": {
        "openai:gpt-5": {"input": 1.25, "cached_input": 0.125, "output": 10.0},
        "openai:gpt-5-mini": {"input": 0.25, "cached_input": 0.025, "output": 2.0},
        "openai:text-embedding-3-small": {"input": 0.02},
        # Audio output dominates TTS cost; OpenAI's published estimate is ~$0.015 per generated minute.
        "openai:gpt-4o-mini-tts": {"characters_as_input": 0.60, "audio_minute": 0.015},
        "openai:gpt-realtime-2.1-mini": {"input": 0.60, "cached_input": 0.06, "output": 2.40,
                                         "audio_input": 10.0, "audio_output": 20.0},
        "openai:gpt-audio-1.5": {"input": 2.50, "output": 10.0, "audio_input": 32.0, "audio_output": 64.0},
        "openai:web_search": {"search_call": 0.01},
        "tavily:credits": {"credit": 0.008},                              # pay-as-you-go; plans $0.005-0.0075
        "openai:gpt-6-luna": {"input": 0.10, "cached_input": 0.01, "output": 0.50},
        "openai:gpt-6.1-terra": {"input": 1.00, "cached_input": 0.05, "output": 5.0},
        "openai:gpt-6.2-sol": {"input": 2.00, "cached_input": 0.10, "output": 10.0},
        "openai:gpt-6.2-astra": {"input": 8.00, "cached_input": 0.40, "output": 40.0},
        "openai:gpt-5.6-luna": {"input": 0.20, "cached_input": 0.02, "output": 1.20},
        "openai:gpt-image-2.6-flare": {"input": 5.0, "output": 30.0},     # text in, image tokens out
        "openai:omni-moderation-latest": {},                              # free
    },
}

PROVIDERS = {"openai": OpenAIProvider, "tavily": TavilyProvider, "ollama": OllamaProvider,
             "searxng": SearxngProvider, "kokoro": KokoroProvider}
FREE_PROVIDERS = {"ollama", "searxng", "kokoro"}   # run on our own machine (the CI runner): nothing is billed
CACHE_WRITE_30M, CACHE_WRITE_12H = 1.25, 2.5   # prompt-cache write rates, x uncached input (GPT-5.6+)
AUDIO_TOKENS_PER_SECOND = 20   # rough planning figure; actual usage is always metered from the response
_ledger_lock = threading.Lock()
_state = {"config": None, "providers": {}, "search_calls": 0}


def register_provider(name, cls):
    """Add an adapter (a Provider subclass) that ai.json can reference by name."""
    if not issubclass(cls, Provider):
        raise TypeError(f"{cls} must subclass shorts.ai.base.Provider")
    PROVIDERS[name] = cls


def _merge(base, override):
    out = dict(base)
    for k, v in override.items():
        out[k] = _merge(out[k], v) if isinstance(v, dict) and isinstance(out.get(k), dict) else v
    return out


def configure(config=None):
    """Load (or inject, for tests) the config; resets cached providers and run counters."""
    if config is None:
        path = os.environ.get("AI_CONFIG") or os.path.join(ROOT, "ai.json")
        config = {}
        if os.path.exists(path):
            with open(path) as f:
                config = json.load(f)
    config = _merge(DEFAULTS, config)
    for role in config["roles"]:
        override = os.environ.get(f"AI_ROLE_{role.upper()}")
        if override:
            provider, _, model = override.partition(":")
            config["roles"][role] = _merge(config["roles"][role], {"provider": provider, **({"model": model} if model else {})})
    _state.update(config=config, providers={}, search_calls=0)
    return config


def _config():
    return _state["config"] or configure()


def _path(p):
    return p if os.path.isabs(p) else os.path.join(ROOT, p)


def _provider(name):
    if name not in _state["providers"]:
        if name not in PROVIDERS:
            raise AIError(f"Unknown AI provider '{name}'; registered: {sorted(PROVIDERS)}")
        _state["providers"][name] = PROVIDERS[name](_config()["providers"].get(name, {}))
    return _state["providers"][name]


def estimate_cost(provider, model, usage):
    prices = _config()["prices"]
    p = prices.get(f"{provider}:{model}", {})
    writes = usage.cache_write_30m_tokens * CACHE_WRITE_30M + usage.cache_write_12h_tokens * CACHE_WRITE_12H
    fresh = max(usage.input_tokens - usage.cached_input_tokens - usage.cache_write_30m_tokens
                - usage.cache_write_12h_tokens, 0)
    cost = ((fresh + writes) * p.get("input", 0)
            + usage.cached_input_tokens * p.get("cached_input", p.get("input", 0))
            + usage.output_tokens * p.get("output", 0)) / 1e6
    cost += usage.characters / 4 * p.get("characters_as_input", 0) / 1e6   # ~4 chars per token
    cost += (usage.audio_input_tokens * p.get("audio_input", 0) + usage.audio_output_tokens * p.get("audio_output", 0)) / 1e6
    if usage.audio_seconds and p.get("audio_minute"):
        cost += usage.audio_seconds / 60 * p["audio_minute"]
    cost += usage.search_calls * prices.get(f"{provider}:web_search", {}).get("search_call", 0)
    cost += usage.credits * prices.get(f"{provider}:credits", {}).get("credit", 0)
    return cost


def speech_cost_per_minute(fallback=0.03):
    """Estimated USD per narrated minute for the configured speech role (budget pre-checks)."""
    s = role_settings("speech")
    if s["provider"] in FREE_PROVIDERS:
        return 0.0
    p = _config()["prices"].get(f"{s['provider']}:{s['model']}", {})
    if p.get("audio_minute"):
        return p["audio_minute"]
    if p.get("audio_output"):
        return AUDIO_TOKENS_PER_SECOND * 60 * p["audio_output"] / 1e6 + 0.002   # + the instructions as text input
    return fallback


def spent_today():
    path, today, total = _path(_config()["ledger"]), datetime.date.today().isoformat(), 0.0
    if os.path.exists(path):
        with open(path) as f:
            for line in f:
                row = json.loads(line)
                if row["ts"].startswith(today):
                    total += row["est_cost_usd"]
    return total


def ledger_rows(run_id=None, root=False):
    """Ledger rows, optionally only those attributed to one run. root=True matches the run that OWNS the work
    (a patch built for a video counts for that video); the default matches the run that made the call."""
    path, rows, key = _path(_config()["ledger"]), [], "root_run_id" if root else "run_id"
    if os.path.exists(path):
        with open(path) as f:
            for line in f:
                if line.strip():
                    row = json.loads(line)
                    if run_id is None or (row.get(key) or row.get("run_id")) == run_id:
                        rows.append(row)
    return rows


def missing_keys(roles):
    """Environment variables the given roles' providers need but the environment lacks (providers that
    declare no key variable, like test fakes, need none)."""
    out = []
    for role in roles:
        settings = _config()["roles"].get(role)
        if not settings:
            continue
        var = _config()["providers"].get(settings["provider"], {}).get("api_key_env")
        if var and not os.environ.get(var) and var not in out:
            out.append(var)
    return out


def role_settings(role):
    """Configured settings for a role (provider, model, ...), without instantiating the provider."""
    settings = _config()["roles"].get(role)
    if not settings:
        raise KeyError(f"AI role '{role}' is not configured; roles: {sorted(_config()['roles'])}")
    return dict(settings)


def check_budget():
    budget = _config()["daily_budget_usd"]
    if budget is not None and spent_today() >= budget:
        raise BudgetExceeded(f"Daily AI budget ${budget:.2f} reached (see {_config()['ledger']})")


def record_usage(role, provider, model, operation, usage):
    """Meter a call made outside a Role (e.g. by an agent runtime SDK). Returns the estimated cost."""
    return _record(role, provider, model, operation, usage)


def _record(role, provider, model, operation, usage):
    cost = estimate_cost(provider, model, usage)
    path = _path(_config()["ledger"])
    os.makedirs(os.path.dirname(path), exist_ok=True)
    row = {"ts": datetime.datetime.now().isoformat(timespec="seconds"), "role": role, "provider": provider,
           "model": model, "operation": operation, **{**vars(usage), "requests": usage.requests or 1},
           "est_cost_usd": round(cost, 6),
           "run_id": telemetry.current_run_id(), "root_run_id": telemetry.root_run_id(),
           "span": telemetry.current_span_name()}
    with _ledger_lock, open(path, "a") as f:     # the footage judge meters calls from worker threads
        f.write(json.dumps(row) + "\n")
    telemetry.record_usage(row)
    return cost


class Role:
    """A provider bound to a role's model and settings, with metering and budget checks."""

    def __init__(self, role, model=None):
        settings = _config()["roles"].get(role)
        if not settings:
            raise KeyError(f"AI role '{role}' is not configured; roles: {sorted(_config()['roles'])}")
        self.role, self.settings = role, settings
        self.provider_name = settings["provider"]
        self.model = model or settings["model"]
        self.provider = _provider(self.provider_name)

    def _guard(self):
        check_budget()

    def _done(self, operation, result):
        _record(self.role, self.provider_name, self.model, operation, result.usage)
        return result

    def generate(self, prompt, **kwargs):
        self._guard()
        kwargs.setdefault("reasoning", self.settings.get("reasoning"))
        if kwargs.get("images") and "detail" in self.settings:
            kwargs.setdefault("image_detail", self.settings["detail"])
        return self._done("generate", self.provider.generate(self.model, prompt, **kwargs))

    def embed(self, texts, **kwargs):
        self._guard()
        return self._done("embed", self.provider.embed(self.model, list(texts), **kwargs))

    def speak(self, text, **kwargs):
        self._guard()
        return self._done("speak", self.provider.speak(self.model, text, **kwargs))

    def image(self, prompt, **kwargs):
        self._guard()
        for k in ("size", "quality"):
            if k in self.settings:
                kwargs.setdefault(k, self.settings[k])
        return self._done("image", self.provider.image(self.model, prompt, **kwargs))

    def moderate(self, text):
        return self._done("moderate", self.provider.moderate(self.model, text))

    def search(self, query, **kwargs):
        """Paid fallback search: cached on disk and capped per run."""
        cfg = _config()
        cache_dir = _path(cfg["search_cache"])
        digest = hashlib.sha1(json.dumps([self.provider_name, self.model, query, kwargs], sort_keys=True,
                                         default=str).encode()).hexdigest()[:16]
        cache = os.path.join(cache_dir, f"{digest}.json")
        max_age = self.settings.get("cache_hours", 0) * 3600
        if max_age and os.path.exists(cache) and datetime.datetime.now().timestamp() - os.path.getmtime(cache) < max_age:
            with open(cache) as f:
                d = json.load(f)
            return SearchResult(answer=d["answer"], sources=[Source(**s) for s in d["sources"]],
                                queries=d["queries"], usage=Usage())
        cap = self.settings.get("max_calls_per_run")
        if cap is not None and _state["search_calls"] >= cap:
            raise BudgetExceeded(f"Web search cap reached ({cap} per run); raise roles.search.max_calls_per_run")
        self._guard()
        _state["search_calls"] += 1
        result = self._done("search", self.provider.search(self.model, query, **kwargs))
        os.makedirs(cache_dir, exist_ok=True)
        with open(cache, "w") as f:
            json.dump({"answer": result.answer, "sources": [vars(s) for s in result.sources],
                       "queries": result.queries}, f, indent=1)
        return result


    def extract(self, urls, **kwargs):
        """Read pages. A page read within `cache_hours` comes from disk, so the same source is never paid for
        twice (desks and follow-up rounds share sources)."""
        urls = list(urls)
        folder, max_age = os.path.join(_path(_config()["search_cache"]), "pages"), self.settings.get("cache_hours", 0) * 3600
        slot = lambda u: os.path.join(folder, hashlib.sha1(f"{self.provider_name}|{u}".encode()).hexdigest()[:16] + ".json")  # noqa: E731
        hits, missing = {}, []
        for u in urls:
            path = slot(u)
            if max_age and os.path.exists(path) and datetime.datetime.now().timestamp() - os.path.getmtime(path) < max_age:
                with open(path) as f:
                    hits[u] = Page(**json.load(f))
            else:
                missing.append(u)
        if not missing:
            return ExtractResult(pages=[hits[u] for u in urls], failed=[], usage=Usage())
        self._guard()
        result = self._done("extract", self.provider.extract(self.model, missing, **kwargs))
        os.makedirs(folder, exist_ok=True)
        for page in result.pages:
            with open(slot(page.url), "w") as f:
                json.dump(vars(page), f)
        fresh = {p.url: p for p in result.pages}
        return ExtractResult(pages=[hits.get(u) or fresh[u] for u in urls if u in hits or u in fresh],
                             failed=result.failed, usage=result.usage)


def text(role="fast", model=None):
    return Role(role, model)


def embedder(model=None):
    return Role("embed", model)


def speech(model=None):
    return Role("speech", model)


def web_search(model=None, role="search"):
    return Role(role, model)


def imager(model=None):
    return Role("image", model)


def moderator(model=None):
    return Role("moderation", model)
