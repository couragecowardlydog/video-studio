"""Capability scout: before anything is built, look for what already exists.

When an agent needs a capability the studio lacks (a graphic the director can't draw, a tool the
producer wants), the scout climbs a ladder from cheapest to most expensive and an agent decides:
  1. reuse      - an existing template / tool / skill already does it (skills catalog match),
  2. installed  - a Python package or node module already in the environment can do the heavy lifting,
  3. registry   - a HyperFrames registry block (~450 animated blocks, Apache-2.0) can be adapted,
  4. packages   - a maintained, permissive open-source package (PyPI / npm metadata, vetted by adopt.py),
  5. build      - the engineer writes it from scratch (python template, web template, or toolkit tool).
The decision and its evidence are written to <evolution_dir>/decisions/<slug>.md, which is also the
engineer's brief, so every build says what was checked first and why it was not enough.
"""
import datetime
import importlib.metadata
import json
import os
import re
import subprocess

from ..graphics import web_render
from . import adopt, plugins, skills
from .team import Member, S, arr, enum, obj

DECISIONS = ("reuse", "adapt_block", "adopt_package", "build_python", "build_web", "decline")
STOP = set("a an the and or of to for in on with by at from as is are be it this that show shows showing graphic graphics "
           "visual animated animation chart template".split())
BLOCK_CHARS = 14000


def settings():
    return plugins.config()["capability_scout"]


def words(text):
    return [w for w in re.findall("[a-z0-9]+", str(text).lower()) if w not in STOP and len(w) > 2]


def reuse_candidates(need, limit=5):
    want = set(words(need))
    scored = []
    for c in skills.catalog():
        name = c.get("template") or c.get("tool") or c.get("name")
        have = set(words(" ".join(str(c.get(k, "")) for k in ("shows", "use_when", "purpose")) + " " + name))
        overlap = len(want & have) / (len(want) or 1)
        if overlap:
            scored.append((round(overlap, 2), name, (c.get("use_when") or c.get("shows") or "")[:200]))
    return [{"name": n, "match": s, "use_when": u} for s, n, u in sorted(scored, reverse=True)[:limit]]


def installed(need, limit=8):
    want = set(words(need))
    out = []
    for d in importlib.metadata.distributions():
        name = d.metadata["Name"] or ""
        text = f"{name} {d.metadata.get('Summary') or ''}"
        if want & set(words(text)):
            out.append({"ecosystem": "pypi", "name": name, "summary": (d.metadata.get("Summary") or "")[:120]})
    pkg = os.path.join(web_render.WEB, "package.json")
    if os.path.exists(pkg):
        for name in plugins.read_json(pkg).get("dependencies") or {}:
            out.append({"ecosystem": "npm", "name": name, "summary": "installed in the web lane"})
    return out[:limit]


def registry(need, limit=6, run=subprocess.run):
    if not settings()["registry_search"] or not os.path.exists(web_render.BIN):
        return []
    try:
        p = run([web_render.BIN, "catalog", *words(need)[:6], "--json"], env=web_render.env(), capture_output=True,
                text=True, timeout=60)
        res = json.loads(p.stdout[p.stdout.index("{"):]).get("results", [])
    except (ValueError, OSError, subprocess.SubprocessError):
        return []
    return [{"name": r["name"], "type": r.get("type"), "title": r.get("title"),
             "description": (r.get("description") or "")[:200]} for r in res[:limit]]


def block_source(name, run=subprocess.run):
    """Fetch a registry block's HTML (hyperframes add into a scratch dir) for the engineer to adapt."""
    import tempfile
    with tempfile.TemporaryDirectory(prefix="hf-block-") as tmp:
        with open(os.path.join(tmp, "index.html"), "w") as f:
            f.write("<html></html>")
        p = run([web_render.BIN, "add", name, "--json", "--no-clipboard", "--dir", tmp], env=web_render.env(),
                capture_output=True, text=True, timeout=120)
        try:
            written = json.loads(p.stdout[p.stdout.index("{"):]).get("written", [])
        except ValueError:
            return ""
        out = []
        for path in written:
            if path.endswith((".html", ".js", ".css")) and os.path.exists(path):
                with open(path) as f:
                    out.append(f"<!-- {os.path.basename(path)} -->\n{f.read()}")
        return "\n".join(out)[:BLOCK_CHARS]


class CapabilityScout(Member):
    key = "capability_scout"
    title = "Capability scout"
    schema_name = "capability_decision"

    def schema(self, **_):
        return obj(decision=enum(list(DECISIONS)), target=S, reason=S, brief=S,
                   lookups=arr(obj(ecosystem=enum(list(adopt.ECOSYSTEMS)), name=S)))

    def instructions(self, **_):
        return """You are the studio's capability scout. Someone needs a capability; decide the CHEAPEST way
to get it that will look professional in a 1080x1920 news short. Climb the ladder in order and stop at
the first rung that truly does the job:
- reuse: an existing template/tool in `reuse` already shows this (target = its name). Prefer this.
- adapt_block: a HyperFrames registry block in `registry` is close (target = block name); the engineer
  adapts it into a web template.
- adopt_package: a maintained permissive open-source package would do the heavy lifting
  (target = "pypi:<name>" or "npm:<name>"). If you need registry metadata first, list up to 3 `lookups`
  and leave decision as your best guess; you will be shown the metadata.
- build_web: build an HTML/GSAP web template (best for motion: charts that grow, maps that move,
  kinetic type). build_python: a Pillow template (static or simple animation) or a toolkit tool.
- decline: the need is vague, a duplicate, or not worth building.
`brief`: what to build or adapt, concretely - inputs, what the viewer sees second by second, and which
existing files to copy the pattern from. `reason`: why the cheaper rungs were not enough."""


def _slug(text):
    return re.sub("[^a-z0-9]+", "_", str(text).lower()).strip("_")[:60]


def _dir():
    return os.path.join(plugins.path(plugins.config()["evolution_dir"]), "decisions")


def scout(tracer, name, need, kind="graphic", log=print, ask=None, run=subprocess.run, get=None):
    """Decide how to get a capability. Returns {"decision", "target", "reason", "brief", "path", "evidence"}."""
    evidence = {"need": need, "kind": kind, "reuse": reuse_candidates(need), "installed": installed(need),
                "registry": registry(need, run=run) if kind == "graphic" else []}
    ask = ask or (lambda prompt: CapabilityScout().ask(tracer, prompt))
    out = ask(json.dumps({"name": name, **evidence}, indent=1))
    if out.get("lookups") and settings()["package_lookup"]:
        metas = []
        for lk in out["lookups"][:3]:
            try:
                m = adopt.lookup(lk["ecosystem"], lk["name"], **({"get": get} if get else {}))
                metas.append({**m, "problems": adopt.vet(m)})
            except Exception as e:
                metas.append({**lk, "problems": [f"lookup failed: {e}"]})
        evidence["packages"] = metas
        out = ask(json.dumps({"name": name, **evidence,
                              "note": "metadata for your lookups is in `packages`; decide now (lookups empty)"},
                             indent=1))
    if out["decision"] == "adapt_block" and out.get("target"):
        evidence["block_source"] = block_source(out["target"], run=run)
        if not evidence["block_source"]:
            out = {**out, "decision": "build_web", "reason": out["reason"] + " (block source unavailable)"}
    path = write_decision(name, need, kind, out, evidence)
    log(f"    scout: {name} -> {out['decision']}" + (f" {out['target']}" if out.get("target") else ""))
    return {**{k: out.get(k, "") for k in ("decision", "target", "reason", "brief")}, "path": path,
            "evidence": {k: v for k, v in evidence.items() if k != "block_source"}}


def write_decision(name, need, kind, out, evidence):
    os.makedirs(_dir(), exist_ok=True)
    path = os.path.join(_dir(), f"{_slug(name)}.md")
    target = f" `{out['target']}`" if out.get("target") else ""
    lines = [f"# Proposal: recurring `{kind}:{name}`", "",
             f"**Decision:** {out['decision']}{target}  ",
             f"**Decided:** {datetime.datetime.now():%Y-%m-%d %H:%M}  ", f"**Need:** {need}  ",
             f"**Why not cheaper:** {out.get('reason', '')}", "", "## Brief", "", out.get("brief", ""), "",
             "## What the scout checked", ""]
    for rung in ("reuse", "installed", "registry", "packages"):
        if evidence.get(rung):
            lines.append(f"- **{rung}:** " + "; ".join(
                f"{e.get('name')}" + (f" ({e.get('license')}, {e.get('released')})" if e.get("license") else "")
                + (f" - {', '.join(e['problems'])}" if e.get("problems") else "") for e in evidence[rung])[:900])
    if evidence.get("block_source"):
        lines += ["", f"## Registry block `{out['target']}` (Apache-2.0) - adapt this", "", "```html",
                  evidence["block_source"], "```"]
    with open(path, "w") as f:
        f.write("\n".join(lines) + "\n")
    return path
