"""Vendor-neutral tracing and cost attribution.

A run opens a Tracer; agents open spans. Any AI call made inside a span (via shorts.ai) is
attributed to that span through `record_usage`, so every dollar can be traced to run -> agent -> call.

    with Tracer(run_dir, run_id) as tracer:
        with tracer.span("writer", archetype="awe") as s:
            ...
            s.set(words=112)

Spans are appended to <run_dir>/trace.jsonl as they close, so partial runs are still inspectable.
Exporters (objects with optional on_run_start/on_run_end/on_span_start/on_span_end) mirror the same
spans to other backends (OpenAI Traces, OpenTelemetry, ...). An exporter failure never breaks a run.
"""
import contextvars
import json
import os
import time
import traceback
import uuid

_tracer = contextvars.ContextVar("tracer", default=None)
_span = contextvars.ContextVar("span", default=None)


RUN_ENV, SPAN_ENV = "STUDIO_RUN_ID", "STUDIO_SPAN"


def current_run_id():
    """Run id of the active tracer, or the one inherited from a parent process (renderer subprocess)."""
    t = _tracer.get()
    return t.run_id if t else os.environ.get(RUN_ENV)


def current_span_name():
    s = _span.get()
    return s.name if s else os.environ.get(SPAN_ENV)


def root_run_id():
    """The run that owns the work: the outermost tracer's id. A patch built for a video belongs to that video."""
    t = _tracer.get()
    while t and t.parent:
        t = t.parent
    return t.run_id if t else os.environ.get(RUN_ENV)


def child_env(span_name=None):
    """Environment for a subprocess so the AI calls it makes are attributed to this run/span."""
    env = dict(os.environ)
    if current_run_id():
        env[RUN_ENV] = current_run_id()
    if span_name or current_span_name():
        env[SPAN_ENV] = span_name or current_span_name()
    return env


def record_usage(row):
    """Called by the AI registry after every metered call."""
    span, tracer = _span.get(), _tracer.get()
    if span:
        span.add_usage(row)
    if tracer:
        tracer.add_usage(row)


class Span:
    def __init__(self, tracer, name, parent, attrs):
        self.tracer, self.name, self.parent = tracer, name, parent
        self.id = uuid.uuid4().hex[:8]
        self.attrs = dict(attrs)
        self.cost_usd, self.calls, self.tokens = 0.0, 0, {"input": 0, "output": 0}
        self.status, self.error, self.events = "ok", None, []
        self._t0, self._token = None, None

    def set(self, **attrs):
        self.attrs.update(attrs)

    def event(self, name, **attrs):
        self.events.append({"t": round(time.time() - self._t0, 3), "name": name, **attrs})

    def add_usage(self, row):
        self.cost_usd += row.get("est_cost_usd", 0.0)
        self.calls += 1
        self.tokens["input"] += row.get("input_tokens", 0)
        self.tokens["output"] += row.get("output_tokens", 0)
        if self.parent:
            self.parent.add_usage(row)

    def __enter__(self):
        self._t0 = time.time()
        self._token = _span.set(self)
        self.tracer._export("on_span_start", self)
        return self

    def __exit__(self, exc_type, exc, tb):
        _span.reset(self._token)
        if exc:
            self.status = "error"
            self.error = f"{exc_type.__name__}: {exc}"
            self.attrs["traceback"] = "".join(traceback.format_exception(exc_type, exc, tb))[-2000:]
        self.tracer._write({
            "span_id": self.id, "parent": self.parent.id if self.parent else None, "name": self.name,
            "status": self.status, "error": self.error, "duration_s": round(time.time() - self._t0, 3),
            "cost_usd": round(self.cost_usd, 6), "ai_calls": self.calls, "tokens": self.tokens,
            "attrs": self.attrs, "events": self.events})
        self.tracer._export("on_span_end", self)
        return False


class Tracer:
    def __init__(self, run_dir, run_id=None, exporters=(), metadata=None):
        self.run_id = run_id or uuid.uuid4().hex[:10]
        self.exporters, self.metadata = list(exporters), dict(metadata or {})
        self.export_errors = []
        self.run_dir = run_dir
        os.makedirs(run_dir, exist_ok=True)
        self.path = os.path.join(run_dir, "trace.jsonl")
        self.cost_usd, self.calls, self.requests, self.spans = 0.0, 0, 0, []
        self._token = None
        self.parent = _tracer.get()     # a tracer opened inside another run's span rolls its cost up to it

    def span(self, name, **attrs):
        return Span(self, name, _span.get(), attrs)

    def add_usage(self, row):
        self.cost_usd += row.get("est_cost_usd", 0.0)
        self.calls += 1
        self.requests += row.get("requests", 1)
        if self.parent:
            self.parent.add_usage(row)

    def _write(self, record):
        record = {"run_id": self.run_id, "ts": time.strftime("%Y-%m-%dT%H:%M:%S"), **record}
        self.spans.append(record)
        with open(self.path, "a") as f:
            f.write(json.dumps(record, default=str) + "\n")

    def _export(self, hook, *args):
        for exporter in self.exporters:
            fn = getattr(exporter, hook, None)
            if fn:
                try:
                    fn(*args)
                except Exception as e:  # observability must never take a run down
                    self.export_errors.append(f"{type(exporter).__name__}.{hook}: {e}")

    def __enter__(self):
        self._token = _tracer.set(self)
        self._export("on_run_start", self)
        return self

    def __exit__(self, *exc):
        self._export("on_run_end", self)
        _tracer.reset(self._token)
        return False


def cost_by_stage(spans, total=None):
    """Exclusive cost per stage. A span's own cost (children excluded) goes to its nearest `stage.*` ancestor
    (or itself); work outside any stage - the orchestrator, calls with no span - is reported as `overhead`.
    The parts always sum to the run total, which span-inclusive sums cannot guarantee."""
    by_id = {s["span_id"]: s for s in spans}
    children = {}
    for s in spans:
        children.setdefault(s["parent"], []).append(s)

    def bucket(span):
        while span:
            if span["name"].startswith("stage."):
                return span["name"][6:]
            span = by_id.get(span["parent"])
        return "overhead"

    out = {}
    for s in spans:
        own = s["cost_usd"] - sum(c["cost_usd"] for c in children.get(s["span_id"], []))
        out[bucket(s)] = out.get(bucket(s), 0.0) + own
    if total is not None:
        roots = sum(s["cost_usd"] for s in spans if s["parent"] not in by_id)
        out["overhead"] = out.get("overhead", 0.0) + max(total - roots, 0.0)
    return {k: round(v, 6) for k, v in out.items() if abs(v) > 1e-9 or k == "overhead"}


def load_trace(run_dir):
    path = os.path.join(run_dir, "trace.jsonl")
    if not os.path.exists(path):
        return []
    with open(path) as f:
        return [json.loads(line) for line in f if line.strip()]
