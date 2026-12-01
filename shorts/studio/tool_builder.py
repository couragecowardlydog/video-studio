"""In-run tool builder: when the executive producer needs a tool the toolkit lacks, get it now.

The producer calls `request_tool` (a name, a purpose, the inputs). The capability scout first checks what
exists (a toolkit tool or skill that already does it, an installed or adoptable package) and writes its
decision to evolution/decisions/<name>.md, which becomes the engineer's brief:
  - reuse: no build; the scout's advice goes back to the producer,
  - decline: not worth building for this story,
  - adopt_package: the package is vetted and installed (adopt.py), then the tool is built on top of it,
  - anything else: the engineer writes ONE new module in shorts/studio/toolkit/ plus its test.
The engineer may only ADD files there, the patch must be red -> green in a sandbox with the full suite
passing, and applying re-runs the suite. After apply the toolkit reloads; a module that fails the strict
tool contract is reverted. Every shipped tool gets a SKILL.md recipe so later runs find it.
"""
import re

from . import adopt, capability, engineer, plugins, skills, toolkit

PACKAGE = "shorts/studio/toolkit/"
BOUNDS = {"allowed_paths": [PACKAGE], "new_files_only": True, "read_paths": [f"{PACKAGE}__init__.py"]}
GUIDE = """
## How a toolkit tool is built

Add ONE new module shorts/studio/toolkit/{name}.py (read shorts/studio/toolkit/__init__.py first) defining:
- TOOL = {{"name": "{name}", "description": <what it returns and when to use it, at least 20 characters>,
  "parameters": <a strict JSON schema object: every property listed in "required",
  "additionalProperties": false>}}
- run(args: dict) -> dict: JSON-serialisable output. Use only the standard library and installed packages.
  Network calls must go through a module-level function the test can replace, and errors must come back
  as {{"error": "..."}} rather than raise.
Add tests/test_evolved_{name}.py asserting that after `toolkit.reload()` "{name}" is in toolkit.TOOLS,
`toolkit.contract_problems(module)` is "", and run() on a fixture (no network) returns the expected keys.
"""


def _slug(text):
    slug = re.sub("[^a-z0-9]+", "_", str(text).lower()).strip("_")[:40]
    return f"tool_{slug}" if slug[:1].isdigit() else slug


def _need(name, purpose, inputs):
    return f"tool '{name}': {purpose} (inputs: {inputs})"


def _brief(path, name, purpose, inputs, run_id):
    with open(path) as f:
        text = f.read()
    extra = ["", "## Request", "", f"- run `{run_id}`: {purpose} (inputs: {inputs})"[:400], GUIDE.format(name=name)]
    with open(path, "w") as f:
        f.write(text + "\n".join(extra) + "\n")
    return path


def build(tracer, run_id, name, purpose, inputs, log=print, fix=engineer.fix, apply=engineer.apply, scout=None,
          reload=toolkit.reload, adopt_fn=adopt.adopt, revert=engineer.revert):
    """Get the tool the producer asked for. Returns {"name", "decision", "status"
    (exists|reused|declined|applied|validated|failed|rolled_back|...), "patch", "tools", "advice", "cost_usd",
    "reason", "next"}."""
    slug = _slug(name)
    out = {"name": slug, "decision": None, "status": None, "patch": None, "tools": [], "advice": None,
           "cost_usd": 0.0, "reason": None, "next": ""}
    if not slug:
        return {**out, "status": "declined", "reason": "the tool needs a name"}
    if slug in toolkit.TOOLS:
        return {**out, "decision": "reuse", "status": "exists", "tools": [slug],
                "next": f"use_tool name={slug}"}
    need = _need(slug, purpose, inputs)
    decision = None
    if plugins.config()["capability_scout"]["enabled"]:
        try:
            decision = (scout or capability.scout)(tracer, slug, need, kind="tool", log=log)
        except Exception as e:  # noqa: BLE001 - a failed scout falls back to a plain build
            log(f"    scout: {slug} failed ({e}); building from scratch")
    if decision is None:
        plain = {"decision": "build_python", "target": "", "reason": "scout unavailable", "brief": purpose}
        decision = {**plain, "path": capability.write_decision(slug, need, "tool", plain, {})}
    out.update(decision=decision["decision"], status=decision["decision"], reason=decision.get("reason"))
    if decision["decision"] == "decline":
        return {**out, "status": "declined", "next": "carry on without it"}
    if decision["decision"] == "reuse":
        target = decision.get("target") or ""
        return {**out, "status": "reused", "tools": [target] if target in toolkit.TOOLS else [],
                "advice": f"use the existing capability '{target}': {decision.get('brief', '')}"[:400],
                "next": f"use_tool name={target}" if target in toolkit.TOOLS else "follow the advice"}
    if decision["decision"] == "adopt_package":
        eco, _, pkg = (decision.get("target") or "").partition(":")
        try:
            adoption = adopt_fn(eco, pkg, why=f"tool {slug}", log=log)
        except Exception as e:  # noqa: BLE001
            adoption = {"status": "rejected", "problems": [str(e)]}
        out["adoption"] = adoption.get("status")
    path = _brief(decision["path"], slug, purpose, inputs, run_id)
    log(f"    engineer: building toolkit tool '{slug}' ({decision['decision']})")
    rec = fix(path, log=log, overrides=BOUNDS)
    out.update(patch=rec["id"], status=rec["status"], cost_usd=rec.get("cost_usd", 0.0),
               reason=rec.get("reason") or out["reason"])
    if rec["status"] == "validated":
        out["status"] = apply(rec["id"], log=log, overrides=BOUNDS)["status"]
        if out["status"] == "applied":
            new = reload()
            broken = {m: p for m, p in toolkit.ERRORS.items() if m == slug}
            if broken or not new:
                problem = "; ".join(broken.values()) or "no new tool registered"
                revert(rec["id"], reason=problem[:500], overrides=BOUNDS)
                for t in new:
                    toolkit.TOOLS.pop(t, None)
                out.update(status="rolled_back", reason=problem[:300])
            else:
                out["tools"] = new
                for t in new:
                    tool = toolkit.TOOLS[t].TOOL
                    skills.write_for(t, "tool", f"{PACKAGE}{toolkit.TOOLS[t].__name__.rsplit('.', 1)[-1]}.py",
                                     tool["description"], ", ".join(tool["parameters"]["properties"]),
                                     body=purpose)
    out["next"] = (f"use_tool name={out['tools'][0]}" if out["tools"]
                   else "carry on without it" if out["status"] != "validated" else "apply the patch")
    log(f"    engineer: tool '{slug}' {out['status']}"
        + (f" -> {', '.join(out['tools'])}" if out["tools"] else ""))
    return out
