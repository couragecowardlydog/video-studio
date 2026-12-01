"""In-run graphics builder: when the picture editor needs a graphic no template draws, get it now.

The director files a `graphic_requests` entry. For each new name the capability scout first climbs its
ladder (reuse an existing template -> installed package -> HyperFrames registry block -> open-source
package -> build) and writes the decision, which becomes the engineer's brief:
  - reuse: no build; the scout's advice goes back to the director for the re-cut,
  - adopt_package: the package is vetted, sandbox-tested and installed (adopt.py), then built on,
  - build_python: a Pillow template module in shorts/graphics/generated/,
  - adapt_block / build_web: a HyperFrames web template folder in shorts/graphics/web/templates/<name>/,
    gated after apply by `hyperframes lint` and a real render of its own example (reverted on failure).
The engineer may only ADD files, the patch must be red -> green in a sandbox with the full suite
passing, and applying re-runs the suite and rolls back on failure. Every shipped capability gets a
SKILL.md recipe, so the director (and every later run) knows when to use it.
"""
from ..graphics import generated, web_render
from . import adopt, capability, engineer, evolve, plugins, skills

PACKAGE = "shorts/graphics/generated/"
WEB = "shorts/graphics/web/templates/"
BOUNDS = {"allowed_paths": [PACKAGE], "new_files_only": True}
WEB_GUIDE = """
## How a web template is built (HyperFrames HTML/GSAP)

Create a NEW folder shorts/graphics/web/templates/{name}/ with:
- index.html: a 1080x1920 composition (use __W__/__H__/__DURATION__ placeholders), GSAP from
  assets/gsap.min.js, ONE paused timeline registered as window.__timelines["main"], everything it shows
  read from the single `data` variable (JSON string: title, note, highlight, duration, items[] with `at`
  seconds). Transparent background; no network fetches. Copy the pattern of
  shorts/graphics/web/templates/route_map/index.html.
- template.json: purpose, use_when, item_fields, min_items, max_items, numeric, fallback (an existing
  Python template, e.g. "compare"), example {{title, items}} - see shorts/graphics/web/templates/route_map/template.json.
- optional prepare.py with prepare(tpl) -> {{"data", "assets"}} for Python-side groundwork.
- the test: tests/test_evolved_{name}.py asserting that after `generated.reload()` "{name}" is in
  generated.TEMPLATES and `generated.TEMPLATES["{name}"].problems(example)` is empty (no rendering, no network).
After apply the template is linted with `hyperframes lint` and its example is rendered for real; it is
reverted if either fails.
"""


def settings():
    return plugins.config()["graphics_builder"]


def wanted(requests):
    """Requests grouped by template name, skipping names the library already draws."""
    out = {}
    for r in requests or []:
        name = evolve.graphic_slug(r.get("name"))
        if name and name not in generated.TEMPLATES:
            out.setdefault(name, []).append(r)
    return out


def bounds(decision, name):
    if decision in ("adapt_block", "build_web"):
        return {"allowed_paths": [f"{WEB}{name}/"], "new_files_only": True, "max_changed_lines": 700,
                "extensions": [".py", ".html", ".json", ".js", ".css"],
                "read_paths": [WEB, PACKAGE]}
    return BOUNDS


def _need(name, reqs):
    return f"graphic '{name}': " + " | ".join(f"{r.get('purpose', '')} (inputs: {r.get('inputs', '')})"
                                               for r in reqs[:4])


def _brief(name, reqs, run_id, decision):
    """The engineer's brief: the scout's decision file, plus the build recipe for its lane."""
    path = decision["path"]
    with open(path) as f:
        text = f.read()
    extra = ["", "## Requests", ""] + [f"- run `{run_id}` beat {r.get('beat')}: {r.get('purpose', '')} "
                                      f"(inputs: {r.get('inputs', '')})"[:300] for r in reqs[-10:]]
    if decision["decision"] in ("adapt_block", "build_web"):
        extra.append(WEB_GUIDE.format(name=name))
    else:
        extra += ["", "Read shorts/graphics/generated/base.py and shorts/graphics/generated/compare.py first.",
                  f"Add shorts/graphics/generated/{name}.py and tests/test_evolved_{name}.py."]
    with open(path, "w") as f:
        f.write(text + "\n".join(extra) + "\n")
    return path


def build(run_id, requests, log=print, fix=engineer.fix, apply=engineer.apply, reload=generated.reload,
          tracer=None, scout=None, gate=web_render.check, adopt_fn=adopt.adopt):
    """Get every missing template the director asked for. Returns one record per requested name:
    {"name", "decision", "patch", "status" (applied|validated|failed|declined|rolled_back|reused|...),
    "templates", "advice", "cost_usd"}."""
    records = []
    use_scout = plugins.config()["capability_scout"]["enabled"] and (scout or tracer)
    for name, reqs in wanted(requests).items():
        decision = {"decision": "build_python", "path": evolve.graphic_proposal(name, [{"run_id": run_id, **r}
                                                                                       for r in reqs])}
        if use_scout:
            try:
                decision = (scout or capability.scout)(tracer, name, _need(name, reqs), log=log)
            except Exception as e:  # noqa: BLE001 - a failed scout falls back to a plain build
                log(f"    scout: {name} failed ({e}); building from scratch")
        out = {"name": name, "decision": decision["decision"], "patch": None, "status": decision["decision"],
               "templates": [], "advice": None, "cost_usd": 0.0, "reason": decision.get("reason")}
        records.append(out)
        if decision["decision"] == "decline":
            continue
        if decision["decision"] == "reuse":
            out.update(status="reused", advice=f"for '{name}' use the existing template "
                                                f"'{decision.get('target')}': {decision.get('brief', '')}"[:400])
            continue
        if decision["decision"] == "adopt_package":
            eco, _, pkg = (decision.get("target") or "").partition(":")
            try:
                adoption = adopt_fn(eco, pkg, why=f"graphic {name}", log=log)
            except Exception as e:  # noqa: BLE001
                adoption = {"status": "rejected", "problems": [str(e)]}
            out["adoption"] = adoption.get("status")
            if adoption.get("status") not in ("adopted", "available"):
                decision["decision"] = "build_python"
        path = _brief(name, reqs, run_id, decision) if use_scout else decision["path"]
        b = bounds(decision["decision"], name)
        log(f"    engineer: building graphic template '{name}' ({decision['decision']})")
        rec = fix(path, log=log, overrides=b)
        out.update(patch=rec["id"], status=rec["status"], cost_usd=rec.get("cost_usd", 0.0),
                   reason=rec.get("reason") or out["reason"])
        if rec["status"] == "validated":
            out["status"] = apply(rec["id"], log=log, overrides=b)["status"]
            if out["status"] == "applied":
                out["templates"] = reload()
                web = [t for t in out["templates"] if getattr(generated.TEMPLATES.get(t), "engine", "") == "web"]
                problems = [p for t in web for p in gate(t)]
                if problems:
                    engineer.revert(rec["id"], reason="; ".join(problems)[:500], overrides=b)
                    for t in out["templates"]:
                        generated.TEMPLATES.pop(t, None)
                    out.update(status="rolled_back", templates=[], reason="; ".join(problems)[:300])
                for t in out["templates"]:
                    cls = generated.TEMPLATES.get(t)
                    if not cls:
                        continue
                    skills.write_for(t, "graphic_template", f"{WEB}{t}/" if t in web else f"{PACKAGE}{t}.py",
                                     cls.use_when, f"{cls.min_items}-{cls.max_items} items with "
                                     f"{', '.join(cls.item_fields)}", body=cls.purpose)
        log(f"    engineer: '{name}' {out['status']}"
            + (f" -> new template(s) {', '.join(out['templates'])}" if out["templates"] else ""))
    return records
